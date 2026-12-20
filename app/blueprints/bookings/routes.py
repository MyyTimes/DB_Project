"""Bookings, payments, cancellation, attendance and certificates (Eren Kadir Çevik).

FR-08, FR-09, FR-13, FR-14, NFR-04, NFR-10. Every multi-step action is one transaction."""

from flask import abort, flash, g, redirect, render_template, request, url_for
from psycopg2 import errors as pgerr
from datetime import date

from app.audit import log_status_change
from app.auth import login_required, role_required          # Ömer (PR #34)
from app.blueprints.coupons.services import CouponError, lock_and_apply_coupon   # Eren Oğuz (PR #36)
from app.database import query, transaction
from app.services.waitlist import on_seat_freed              # Eray (PR #32)


from . import bp
from . import queries as q

PAYMENT_METHODS = ["CREDIT_CARD", "DEBIT_CARD", "WALLET"]


class BookingError(Exception):
    """Raised inside a transaction: everything is rolled back and the message is shown."""


def _release_seat(cur, session_id):
    """A seat became free: hold it for the next waiting user (M2 Section 8), otherwise give it back."""
    if on_seat_freed(cur, session_id) is None:
        cur.execute(q.FREE_SEAT, (session_id,))


def _book(cur, user_id, session_id, coupon_code, method, approve):
    """M2 Section 8 'Book a session and pay'. Returns (booking_id, final booking status)."""
    # 1) lock the group row: every other booking or cancellation of this group waits for us
    cur.execute(q.LOCK_SESSION, (session_id,))
    s = cur.fetchone()
    if s is None:
        raise BookingError("This group does not exist or its workshop was removed.")
    cur.execute(q.EXPIRE_HELD, (session_id,))
    for _ in cur.fetchall():                       # each expired hold passes its seat on
        _release_seat(cur, session_id)

    # 2) who may book what
    cur.execute(q.USER_CAN_BOOK, (user_id,))
    if cur.fetchone() is None:
        raise BookingError("This account cannot make bookings.")
    if user_id == s["instructor_id"]:
        raise BookingError("Instructors cannot book their own workshop.")
    if not s["is_open"]:
        raise BookingError("This group has already started.")

    # 3) the seat: one held for this user (NOTIFIED) or a free one
    cur.execute(q.TAKE_HELD_SEAT, (session_id, user_id))
    if cur.fetchone() is None:
        cur.execute(q.TAKE_FREE_SEAT, (session_id,))
        if cur.fetchone() is None:
            raise BookingError("This group is full. You can join the waiting list.")

    # 4) coupon: Eren Oğuz's helper locks the coupon row, checks it, computes the price
    #    from base_price (TA feedback 7) and already adds 1 to used_count
    coupon_id, final_price = None, s["price"]
    if coupon_code:
        c = lock_and_apply_coupon(cur, coupon_code, s["workshop_id"], s["price"])
        coupon_id, final_price = c["coupon_id"], c["final_price"]

    # 5) PENDING booking, then the simulated payment
    cur.execute(q.INSERT_BOOKING, {"user_id": user_id, "session_id": session_id, "coupon_id": coupon_id,
                                   "list_price": s["price"], "final_price": final_price})
    booking_id = cur.fetchone()["booking_id"]
    log_status_change(cur, "bookings", booking_id, None, "PENDING", user_id)

    pay_status = "APPROVED" if approve else "REJECTED"
    cur.execute(q.INSERT_PAYMENT, (booking_id, final_price, method, pay_status))
    payment_id = cur.fetchone()["payment_id"]
    log_status_change(cur, "payments", payment_id, None, pay_status, user_id)

    if approve:
        cur.execute(q.SET_BOOKING_STATUS, ("CONFIRMED", booking_id))
        log_status_change(cur, "bookings", booking_id, "PENDING", "CONFIRMED", None)
        return booking_id, "CONFIRMED"

    cur.execute(q.SET_BOOKING_STATUS, ("CANCELLED", booking_id))
    log_status_change(cur, "bookings", booking_id, "PENDING", "CANCELLED", None)
    if coupon_id:                                  # M2: only an approved payment uses the coupon
        cur.execute(q.COUPON_RETURN, (coupon_id,))
    _release_seat(cur, session_id)
    return booking_id, "CANCELLED"


@bp.route("/new/<int:session_id>", methods=["GET", "POST"])
@login_required
def create_booking(session_id):
    """The "Book" button of the workshop detail page (#37) links here."""
    user_id = g.user_id
    if request.method == "GET":
        s = query(q.SESSION_INFO, (session_id,), one=True)
        if s is None:
            abort(404)
        return render_template("bookings/new.html", s=s, methods=PAYMENT_METHODS)

    method = request.form.get("method")
    if method not in PAYMENT_METHODS:
        flash("Choose a payment method.", "danger")
        return redirect(url_for(".create_booking", session_id=session_id))
    approve = request.form.get("outcome", "approve") == "approve"     # simulated payment
    try:
        with transaction() as cur:
            booking_id, status = _book(cur, user_id, session_id,
                                       request.form.get("coupon", "").strip(), method, approve)
    except (BookingError, CouponError) as e:
        flash(str(e), "danger")
        return redirect(url_for(".create_booking", session_id=session_id))
    except pgerr.UniqueViolation:                  # uq_bookings_active_user_session
        flash("You already have an active booking in this group.", "warning")
        return redirect(url_for(".my_bookings"))

    if status == "CONFIRMED":
        flash(f"Booking #{booking_id} is confirmed.", "success")
    else:
        flash(f"The payment was rejected, so booking #{booking_id} was cancelled and the seat released.", "warning")
    return redirect(url_for(".my_bookings"))


@bp.route("/mine")
@login_required
def my_bookings():
    user_id = g.user_id
    return render_template("bookings/mine.html", rows=query(q.MY_BOOKINGS, (user_id,)))


@bp.route("/<int:booking_id>/cancel", methods=["POST"])
@login_required
def cancel_booking(booking_id):
    """M2 Section 8 'Cancel a booking': refund, audit, and the seat goes to the waiting list first."""
    user_id = g.user_id
    try:
        with transaction() as cur:
            cur.execute(q.LOCK_BOOKING, (booking_id, user_id))   # only your own booking
            b = cur.fetchone()
            if b is None:
                abort(404)
            if b["status"] == "CANCELLED":
                raise BookingError("This booking is already cancelled.")
            if b["is_attended"] or not b["is_open"]:
                raise BookingError("The group has started, so this booking can no longer be cancelled.")
            cur.execute(q.LOCK_SESSION_ROW, (b["session_id"],))
            cur.execute(q.SET_BOOKING_STATUS, ("CANCELLED", booking_id))
            log_status_change(cur, "bookings", booking_id, b["status"], "CANCELLED", user_id)
            cur.execute(q.REFUND, (booking_id,))
            paid = cur.fetchone()
            if paid:
                log_status_change(cur, "payments", paid["payment_id"], "APPROVED", "REFUNDED", None)
            held_for = on_seat_freed(cur, b["session_id"])
            if held_for is None:
                cur.execute(q.FREE_SEAT, (b["session_id"],))
    except BookingError as e:
        flash(str(e), "danger")
    else:
        extra = " The seat is now held for the first person on the waiting list." if held_for else ""
        flash("Booking cancelled and refunded." + extra, "success")
    return redirect(url_for(".my_bookings"))


def _own_session_or_403(session_id):
    """Only the workshop's instructor or an admin may take attendance (same rule as workshops/routes.py)."""
    head = query(q.SESSION_HEAD, (session_id,), one=True)
    if head is None:
        abort(404)
    if g.role != "ADMIN" and head["instructor_id"] != g.user_id:
        abort(403)
    return head


@bp.route("/sessions/<int:session_id>/attendance", methods=["GET", "POST"])
@role_required("INSTRUCTOR", "ADMIN")
def attendance(session_id):
    """FR-14: the instructor marks every lesson."""
    marker_id = g.user_id
    head = _own_session_or_403(session_id)
    meetings = query(q.MEETINGS, (session_id,))
    started = [m for m in meetings if m["started"]]
    meeting_id = request.values.get("meeting_id", type=int) or (started[-1]["meeting_id"] if started else None)

    if request.method == "POST" and meeting_id:
        present = set(request.form.getlist("present", type=int))
        skipped = 0
        try:
            with transaction() as cur:
                cur.execute(q.LOCK_SESSION_ROW, (session_id,))
                for bid in request.form.getlist("booking", type=int):
                    cur.execute(q.UPSERT_ATTENDANCE, {"booking_id": bid, "meeting_id": meeting_id,
                                                      "session_id": session_id, "is_present": bid in present,
                                                      "marked_by": marker_id})
                    skipped += cur.rowcount == 0
        except pgerr.ForeignKeyViolation:          # fk_attendance_meeting: lesson of another group
            flash("This lesson does not belong to this group.", "danger")
        else:
            if skipped:
                flash(f"{skipped} participant(s) not changed: their attendance is final "
                      "because a certificate has been issued.", "warning")
            flash("Attendance saved.", "success")
        return redirect(url_for(".attendance", session_id=session_id, meeting_id=meeting_id))

    sheet = query(q.ATTENDANCE_SHEET, {"session_id": session_id, "meeting_id": meeting_id}) if meeting_id else []
    summary = query(q.ATTENDANCE_SUMMARY, {"sid": session_id})
    near_misses = query(q.NEAR_MISSES, {"sid": session_id}) if head["finished"] else []
    absence_runs = query(q.ABSENCE_RUNS, {"sid": session_id})
    return render_template("bookings/attendance.html", head=head, meetings=meetings, meeting_id=meeting_id,
                           sheet=sheet, summary=summary, near_misses=near_misses, absence_runs=absence_runs)

@bp.route("/sessions/<int:session_id>/attendance/delete", methods=["POST"])
@role_required("INSTRUCTOR", "ADMIN")
def delete_attendance(session_id):
    """D of CRUD: clear the attendance of one lesson, only while nobody in the group is marked attended."""
    _own_session_or_403(session_id)
    meeting_id = request.form.get("meeting_id", type=int)
    if meeting_id is None:
        abort(400)
    with transaction() as cur:
        cur.execute(q.LOCK_SESSION_ROW, (session_id,))
        cur.execute(q.GROUP_HAS_ATTENDED, (session_id,))
        locked = cur.fetchone()["locked"]
        deleted = 0
        if not locked:
            cur.execute(q.DELETE_LESSON_ATTENDANCE, {"sid": session_id, "meeting_id": meeting_id})
            deleted = cur.rowcount
    if locked:
        flash("Attendance can no longer be deleted: certificates have been issued for this group.", "danger")
    elif deleted == 0:
        flash("This lesson has no attendance records.", "info")
    else:
        flash(f"{deleted} attendance record(s) deleted.", "success")
    return redirect(url_for(".attendance", session_id=session_id, meeting_id=meeting_id))

@bp.route("/sessions/<int:session_id>/certificates", methods=["POST"])
@role_required("INSTRUCTOR", "ADMIN")
def issue_certificates(session_id):
    """FR-14 + NFR-02: certificates only for CONFIRMED bookings present at >= 80 % of the lessons."""
    _own_session_or_403(session_id)
    with transaction() as cur:
        cur.execute(q.LOCK_SESSION_ROW, (session_id,))
        cur.execute(q.REFRESH_ATTENDED, {"sid": session_id})
        cur.execute(q.ISSUE_CERTIFICATES, {"sid": session_id})
        issued = cur.fetchall()
    if issued:
        flash(f"{len(issued)} certificate(s) issued.", "success")
    else:
        flash("No new certificates: the group has not finished, or nobody new reached 80 %.", "info")
    return redirect(url_for(".attendance", session_id=session_id))


@bp.route("/groups")
@role_required("INSTRUCTOR", "ADMIN")
def my_groups():
    """Q-03: finished groups with attendance and certificate counts, and who still waits for a certificate."""
    params = {"iid": None if g.role == "ADMIN" else g.user_id}
    groups = query(q.GROUP_SUMMARY, params)
    waiting = query(q.WAITING_CERTIFICATES, params)
    return render_template("bookings/groups.html", groups=groups, waiting=waiting)

ADMIN_PAGE = 50

def _date_arg(name):
    try:
        return date.fromisoformat(request.args.get(name, ""))
    except ValueError:
        return None


def _choice(name, allowed):
    value = request.args.get(name) or None
    return value if value in allowed else None


@bp.route("/admin")
@role_required("ADMIN")
def admin_bookings():
    """Admin: every booking with its payment, filtered and paged."""
    f = {
        "status":    _choice("status", {"PENDING", "CONFIRMED", "CANCELLED"}),
        "pay":       _choice("pay", {"APPROVED", "REJECTED", "REFUNDED", "NONE"}),
        "method":    _choice("method", {"CREDIT_CARD", "DEBIT_CARD", "WALLET"}),
        "date_from": _date_arg("from"),
        "date_to":   _date_arg("to"),
        "q":         (request.args.get("q") or "").strip() or None,
    }
    if f["date_from"] and f["date_to"] and f["date_from"] > f["date_to"]:
        flash("The start date is after the end date; the date filter was ignored.", "warning")
        f["date_from"] = f["date_to"] = None

    page = max(request.args.get("page", 1, type=int), 1)
    rows = query(q.ADMIN_BOOKINGS, {**f, "limit": ADMIN_PAGE + 1, "offset": (page - 1) * ADMIN_PAGE})
    totals = query(q.ADMIN_BOOKING_TOTALS, f, one=True)
    return render_template("bookings/admin.html", rows=rows[:ADMIN_PAGE], has_next=len(rows) > ADMIN_PAGE, \
            page=page, totals=totals, f=f)