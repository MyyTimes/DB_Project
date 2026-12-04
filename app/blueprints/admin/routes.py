from flask import abort, flash, redirect, render_template, request, url_for

from app.database import execute, query

from . import bp
from . import queries as q

VALID_ROLES = {"USER", "INSTRUCTOR", "ADMIN"}


@bp.route("/users")
def list_users():
    role = request.args.get("role") or None
    if role not in VALID_ROLES:
        role = None
    show_deleted = request.args.get("show_deleted") == "1"

    users = query(q.LIST_USERS, {"role": role, "show_deleted": show_deleted})
    pending_apps = query(q.PENDING_APPLICATIONS_Q05)
    return render_template(
        "admin/users.html",
        users=users,
        pending_apps=pending_apps,
        role=role,
        show_deleted=show_deleted,
    )


@bp.route("/users/<int:user_id>/toggle-ban", methods=["POST"])
def toggle_ban(user_id):
    user = query(q.GET_USER, (user_id,), one=True)
    if user is None or user["is_deleted"]:
        abort(404)
    new_state = not user["is_banned"]
    execute(q.SET_USER_BAN, (new_state, user_id))
    flash(
        f"User \"{user['full_name']}\" {'banned' if new_state else 'unbanned'}.",
        "warning" if new_state else "success",
    )
    return redirect(url_for(".list_users"))


@bp.route("/users/<int:user_id>/delete", methods=["POST"])
def soft_delete_user(user_id):
    updated = execute(q.SOFT_DELETE_USER, (user_id,))
    if updated == 0:
        abort(404)
    flash("User soft-deleted (history preserved).", "success")
    return redirect(url_for(".list_users"))