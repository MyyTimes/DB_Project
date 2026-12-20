from flask import abort, flash, g, redirect, render_template, request, url_for
from psycopg2 import OperationalError, errors as pgerr

from app.auth import login_required
from app.database import execute, query, transaction
from app.services.waitlist import on_seat_freed, release_expired_holds

from . import bp
from . import queries as q


@bp.before_app_request
def expire_old_holds():
    if request.endpoint == "static":
        return
    try:
        release_expired_holds()
    except OperationalError:
        pass


def _held_seat_count():
    if g.get("user_id") is None:
        return 0
    try:
        return query(q.HELD_SEAT_COUNT, (g.user_id,), one=True)["held"]
    except OperationalError:
        return 0


@bp.app_context_processor
def inject_held_seat_count():
    return {"held_seat_count": _held_seat_count}


@bp.route("/")
@login_required
def my_waitlist():
    entries = query(q.MY_WAITLIST, (g.user_id,))
    return render_template("waitlist/list.html", entries=entries)


@bp.route("/join/<int:session_id>", methods=["POST"])
@login_required
def join_waitlist(session_id):
    try:
        entry = execute(q.JOIN_WAITLIST, {"user_id": g.user_id, "session_id": session_id})
    except pgerr.UniqueViolation:
        flash("You are already on the waitlist for this group.", "warning")
    else:
        if entry is None:
            flash("You can join the waitlist only for an upcoming full group that you have not booked.", "danger")
        else:
            flash("You joined the waitlist.", "success")
    return redirect(url_for(".my_waitlist"))


@bp.route("/<int:waitlist_id>/leave", methods=["POST"])
@login_required
def leave_waitlist(waitlist_id):
    with transaction() as cur:
        cur.execute(q.LEAVE_WAITLIST, (waitlist_id, g.user_id))
        entry = cur.fetchone()
        if entry is not None and entry["status"] == "NOTIFIED":
            if on_seat_freed(cur, entry["session_id"]) is None:
                cur.execute(q.RELEASE_SEAT, (entry["session_id"],))

    if entry is None:
        abort(404)
    flash("You left the waitlist.", "success")
    return redirect(url_for(".my_waitlist"))