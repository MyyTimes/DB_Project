from datetime import date, datetime, timezone

from flask import abort, flash, g, redirect, render_template, request, url_for
from psycopg2 import errors as pgerr

from app.auth import role_required
from app.database import execute, query, transaction

from . import bp
from . import queries as q
from .scheduling import MAX_MEETINGS, MAX_RANGE_DAYS, WEEKDAYS, generate_meetings

PAGE_SIZE = 20


class ScheduleError(Exception):
    """Raised inside the create transaction to roll it back and show `message` next to `field`."""

    def __init__(self, field, message):
        super().__init__(message)
        self.field = field
        self.message = message


def _actor():
    """Who is acting: used by the SQL to limit instructors to their own workshops."""
    return {"user_id": g.user_id, "is_admin": g.role == "ADMIN"}


def _require_owner(session):
    """Only the instructor who teaches the workshop, or an admin, may change a session."""
    if g.role != "ADMIN" and session["instructor_id"] != g.user_id:
        abort(403)


def _form_choices():
    return {
        "workshops": query(q.LIST_WORKSHOP_CHOICES, _actor()),
        "locations": query(q.LIST_LOCATION_CHOICES),
        "weekdays": WEEKDAYS,
    }


def _parse_int(value, field, errors, low, high):
    try:
        number = int(value)
    except (TypeError, ValueError):
        errors[field] = "Enter a whole number."
        return None
    if not low <= number <= high:
        errors[field] = f"Must be between {low} and {high}."
        return None
    return number


def _read_common_fields(form, errors):
    """Fields shared by the create and edit forms."""
    group_name = form.get("group_name", "").strip()
    if not group_name:
        errors["group_name"] = "Give the group a name, e.g. 'Tue–Thu evening group'."
    elif len(group_name) > 50:
        errors["group_name"] = "At most 50 characters."
    return {
        "group_name": group_name,
        "location_id": _parse_int(form.get("location_id"), "location_id", errors, 1, 2**31 - 1),
        "capacity": _parse_int(form.get("capacity"), "capacity", errors, 1, 500),
    }


# ---------- Read ----------

@bp.route("/")
def list_sessions():
    when = request.args.get("when", "upcoming")
    if when not in ("upcoming", "past", "all"):
        when = "upcoming"
    city = request.args.get("city") or None
    page = max(request.args.get("page", 1, type=int), 1)

    rows = query(q.LIST_SESSIONS, {
        "when": when,
        "city": city,
        "limit": PAGE_SIZE + 1,  # one extra row tells us whether there is a next page
        "offset": (page - 1) * PAGE_SIZE,
    })
    return render_template(
        "sessions/list.html",
        sessions=rows[:PAGE_SIZE],
        has_next=len(rows) > PAGE_SIZE,
        page=page,
        when=when,
        city=city,
        cities=[row["city"] for row in query(q.LIST_CITIES)],
    )


@bp.route("/seats")
@role_required("ADMIN")
def seat_check():
    """Q-11: stored vs counted free seats for every group that has not started yet."""
    city = request.args.get("city") or None
    only_drift = request.args.get("only_drift") == "1"
    page = max(request.args.get("page", 1, type=int), 1)

    rows = query(q.SEAT_CHECK, {
        "city": city,
        "only_drift": only_drift,
        "limit": PAGE_SIZE + 1,
        "offset": (page - 1) * PAGE_SIZE,
    })
    return render_template(
        "sessions/seats.html",
        rows=rows[:PAGE_SIZE],
        has_next=len(rows) > PAGE_SIZE,
        page=page,
        city=city,
        only_drift=only_drift,
        cities=[row["city"] for row in query(q.LIST_CITIES)],
    )


@bp.route("/<int:session_id>")
def session_detail(session_id):
    session = query(q.GET_SESSION, (session_id,), one=True)
    if session is None:
        abort(404)
    return render_template("sessions/detail.html", s=session, meetings=query(q.LIST_MEETINGS, (session_id,)))


# ---------- Create ----------

@bp.route("/new", methods=["GET", "POST"])
@role_required("INSTRUCTOR", "ADMIN")
def create_session():
    form = request.form if request.method == "POST" else {"workshop_id": request.args.get("workshop_id", "")}
    errors = {}

    if request.method == "POST":
        data = _read_common_fields(form, errors)
        data["workshop_id"] = _parse_int(form.get("workshop_id"), "workshop_id", errors, 1, 2**31 - 1)
        weekdays = {int(d) for d in form.getlist("weekdays") if d.isdigit() and 0 <= int(d) <= 6}

        try:
            start_date = date.fromisoformat(form.get("start_date", ""))
            end_date = date.fromisoformat(form.get("end_date", ""))
        except ValueError:
            errors["start_date"] = "Pick a start and an end date."
            start_date = end_date = None
        try:
            start_time = datetime.strptime(form.get("start_time", ""), "%H:%M").time()
        except ValueError:
            errors["start_time"] = "Pick the lesson start time."
            start_time = None

        if start_date and end_date:
            if end_date < start_date:
                errors["end_date"] = "The end date cannot be before the start date."
            elif (end_date - start_date).days > MAX_RANGE_DAYS:
                errors["end_date"] = "A group can run for at most one year."
            elif end_date > start_date and not weekdays:
                errors["weekdays"] = "Pick at least one weekday (or use the same start and end date for a one-day workshop)."

        if not errors:
            try:
                session_id = _schedule_session(data, start_date, end_date, weekdays, start_time)
            except ScheduleError as exc:
                errors[exc.field] = exc.message
            except pgerr.ForeignKeyViolation:
                errors["location_id"] = "That location does not exist any more."
            else:
                flash("Session created with its lesson calendar.", "success")
                return redirect(url_for(".session_detail", session_id=session_id))

    status = 400 if errors else 200
    return render_template("sessions/new.html", form=form, errors=errors, **_form_choices()), status


def _schedule_session(data, start_date, end_date, weekdays, start_time):
    """Insert one sessions row and all its session_meetings rows in ONE transaction.

    Steps: read the workshop -> lock its instructor -> build the lesson dates ->
    check they do not overlap the instructor's other lessons -> insert session -> insert meetings.
    Any ScheduleError (or database error) rolls everything back.
    """
    with transaction() as cur:
        cur.execute(q.GET_WORKSHOP_FOR_SCHEDULING, {"workshop_id": data["workshop_id"], **_actor()})
        workshop = cur.fetchone()
        if workshop is None:
            raise ScheduleError("workshop_id", "Pick one of your own workshops (it may have been deleted).")

        cur.execute(q.LOCK_INSTRUCTOR, (workshop["instructor_id"],))

        meetings = generate_meetings(start_date, end_date, weekdays, start_time, workshop["duration_minutes"])
        if not meetings:
            raise ScheduleError("weekdays", "None of the chosen weekdays falls inside this date range.")
        if len(meetings) > MAX_MEETINGS:
            raise ScheduleError("end_date", f"That is {len(meetings)} lessons; the limit is {MAX_MEETINGS}.")
        if meetings[0][0] <= datetime.now(timezone.utc):
            raise ScheduleError("start_date", "The first lesson must be in the future.")

        arrays = {"starts": [m[0] for m in meetings], "ends": [m[1] for m in meetings]}

        cur.execute(q.FIND_OVERLAP, {**arrays, "instructor_id": workshop["instructor_id"]})
        clash = cur.fetchone()
        if clash:
            raise ScheduleError(
                "start_time",
                f"The instructor already teaches \"{clash['title']}\" ({clash['group_name']}) "
                f"on {clash['start_local']:%d.%m.%Y %H:%M}.",
            )

        cur.execute(q.INSERT_SESSION, data)
        session_id = cur.fetchone()["session_id"]
        cur.execute(q.INSERT_MEETINGS, {**arrays, "session_id": session_id})
        return session_id


# ---------- Update ----------

@bp.route("/<int:session_id>/edit", methods=["GET", "POST"])
@role_required("INSTRUCTOR", "ADMIN")
def edit_session(session_id):
    session = query(q.GET_SESSION, (session_id,), one=True)
    if session is None:
        abort(404)
    _require_owner(session)

    form, errors = session, {}
    if request.method == "POST":
        form = request.form
        data = _read_common_fields(form, errors)
        if not errors:
            try:
                execute(q.UPDATE_SESSION, {**data, "session_id": session_id})
            except pgerr.CheckViolation:
                taken = session["capacity"] - session["remaining_capacity"]
                errors["capacity"] = f"{taken} seats are already taken, so the capacity cannot be lower than that."
            except pgerr.ForeignKeyViolation:
                errors["location_id"] = "That location does not exist any more."
            else:
                flash("Session updated.", "success")
                return redirect(url_for(".session_detail", session_id=session_id))

    return render_template(
        "sessions/edit.html", s=session, form=form, errors=errors, locations=query(q.LIST_LOCATION_CHOICES)
    ), 400 if errors else 200


# ---------- Delete ----------

@bp.route("/<int:session_id>/delete", methods=["POST"])
@role_required("INSTRUCTOR", "ADMIN")
def delete_session(session_id):
    session = query(q.GET_SESSION, (session_id,), one=True)
    if session is None:
        abort(404)
    _require_owner(session)
    try:
        deleted = execute(q.DELETE_SESSION, (session_id,))
    except pgerr.ForeignKeyViolation:
        flash("This session already has bookings, so it cannot be deleted.", "danger")
        return redirect(url_for(".session_detail", session_id=session_id))
    if deleted == 0:
        abort(404)
    flash("Session and its lesson calendar deleted.", "success")
    return redirect(url_for(".list_sessions"))
