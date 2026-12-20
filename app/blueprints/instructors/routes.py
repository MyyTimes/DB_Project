from datetime import date
from decimal import Decimal

from flask import abort, flash, g, redirect, render_template, request, url_for

from psycopg2 import errors as pgerr

from app.auth import login_required, role_required
from app.database import execute, query, transaction

from . import bp
from . import queries as q

# The public profile and list are open to everyone. Editing the profile and the earnings
# dashboard are only for the instructor themself and for admins.


def _get_instructor_or_404(user_id):
    instructor = query(q.GET_INSTRUCTOR, (user_id,), one=True)
    if instructor is None:
        abort(404)
    return instructor


def _require_self_or_admin(user_id):
    if g.role != "ADMIN" and g.user_id != user_id:
        abort(403)


@bp.route("/")
def list_instructors():
    return render_template("instructors/list.html", instructors=query(q.LIST_INSTRUCTORS))


@bp.route("/<int:user_id>")
def instructor_profile(user_id):
    instructor = _get_instructor_or_404(user_id)
    workshops = query(q.LIST_INSTRUCTOR_WORKSHOPS, (user_id,))
    return render_template("instructors/profile.html", i=instructor, workshops=workshops)


@bp.route("/<int:user_id>/edit", methods=["GET", "POST"])
@login_required
def edit_instructor(user_id):
    _require_self_or_admin(user_id)
    instructor = _get_instructor_or_404(user_id)
    form, errors = instructor, {}

    if request.method == "POST":
        form = {
            "bio": request.form.get("bio", "").strip(),
            "expertise": request.form.get("expertise", "").strip(),
            "qualifications": request.form.get("qualifications", "").strip(),
        }
        if not form["bio"]:
            errors["bio"] = "The public bio cannot be empty."
        if not form["expertise"]:
            errors["expertise"] = "Enter an area of expertise, e.g. Pottery."
        elif len(form["expertise"]) > 100:
            errors["expertise"] = "At most 100 characters."

        if not errors:
            execute(q.UPDATE_INSTRUCTOR, {
                **form,
                "qualifications": form["qualifications"] or None,  # optional column -> NULL
                "user_id": user_id,
            })
            flash("Profile updated.", "success")
            return redirect(url_for(".instructor_profile", user_id=user_id))

    return render_template("instructors/edit.html", i=instructor, form=form, errors=errors), 400 if errors else 200


@bp.route("/<int:user_id>/dashboard")
@login_required
def dashboard(user_id):
    """Q-02: earnings, bookings, occupancy and rating per workshop, plus totals."""
    _require_self_or_admin(user_id)
    instructor = _get_instructor_or_404(user_id)

    # Optional period: groups whose first lesson is between these Turkey dates (inclusive).
    period, error = {}, None
    for key in ("date_from", "date_to"):
        raw = request.args.get(key, "").strip()
        try:
            period[key] = date.fromisoformat(raw) if raw else None
        except ValueError:
            error, period[key] = "Enter dates as YYYY-MM-DD.", None
    if period["date_from"] and period["date_to"] and period["date_from"] > period["date_to"]:
        error = "The start date must not be after the end date."
    if error:
        flash(error, "danger")
        period = {"date_from": None, "date_to": None}

    rows = query(q.INSTRUCTOR_DASHBOARD, {"instructor_id": user_id, **period})

    total_seats = sum(r["total_seats"] for r in rows)
    review_count = sum(r["review_count"] for r in rows)
    totals = {
        "earned": sum((r["earned"] for r in rows), Decimal("0")),
        "confirmed_bookings": sum(r["confirmed_bookings"] for r in rows),
        "session_count": sum(r["session_count"] for r in rows),
        "occupancy_pct": round(100 * sum(r["taken_seats"] for r in rows) / total_seats, 1) if total_seats else None,
        # weighted by the number of reviews of each workshop
        "avg_rating": round(sum(r["avg_rating"] * r["review_count"] for r in rows if r["avg_rating"]) / review_count, 2)
        if review_count else None,
        "review_count": review_count,
    }
    return render_template("instructors/dashboard.html", i=instructor, rows=rows, totals=totals, period=period)


@bp.route("/<int:user_id>/delete", methods=["POST"])
@role_required("ADMIN")
def delete_instructor(user_id):
    """Take the instructor role back: delete the instructors row and demote the user, atomically."""
    instructor = _get_instructor_or_404(user_id)
    try:
        with transaction() as cur:
            cur.execute(q.DELETE_INSTRUCTOR, (user_id,))
            cur.execute(q.DEMOTE_USER, (user_id,))
    except pgerr.ForeignKeyViolation:
        flash(f"{instructor['full_name']} owns workshops, so the instructor role cannot be removed. "
              "Their workshops and booking history must stay linked to them.", "danger")
        return redirect(url_for(".instructor_profile", user_id=user_id))
    flash(f"{instructor['full_name']} is no longer an instructor (account kept as a regular user).", "success")
    return redirect(url_for(".list_instructors"))
