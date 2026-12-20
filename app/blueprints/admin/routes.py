from flask import abort, flash, g, redirect, render_template, request, url_for
from psycopg2 import errors as pgerr

from app.auth import role_required
from app.database import execute, query, transaction

from . import bp
from . import queries as q

VALID_ROLES = {"USER", "INSTRUCTOR", "ADMIN"}
VALID_AUDIT_TABLES = {"bookings", "payments"}
VALID_AUDIT_STATUSES = {"PENDING", "CONFIRMED", "CANCELLED", "APPROVED", "REJECTED", "REFUNDED"}
PAGE_SIZE = 50


class _ApprovalAbort(Exception):
    """Raised inside the approval transaction to trigger an atomic rollback."""


@bp.route("/")
@role_required("ADMIN")
def index():
    return redirect(url_for(".list_users"))


@bp.route("/users")
@role_required("ADMIN")
def list_users():
    role = request.args.get("role") or None
    if role not in VALID_ROLES:
        role = None
    show_deleted = request.args.get("show_deleted") == "1"
    search_q = request.args.get("q", "").strip() or None
    page = max(request.args.get("page", 1, type=int), 1)

    filter_params = {"role": role, "show_deleted": show_deleted, "q": search_q}
    rows = query(
        q.LIST_USERS,
        {
            **filter_params,
            "limit": PAGE_SIZE + 1,
            "offset": (page - 1) * PAGE_SIZE,
        },
    )
    total_users = query(q.COUNT_USERS, filter_params, one=True)["total"]
    pending_apps = query(q.PENDING_APPLICATIONS_Q05)
    return render_template(
        "admin/users.html",
        users=rows[:PAGE_SIZE],
        total_users=total_users,
        page=page,
        has_next=len(rows) > PAGE_SIZE,
        pending_apps=pending_apps,
        role=role,
        show_deleted=show_deleted,
        search_q=search_q or "",
    )


@bp.route("/category-completers")
@role_required("ADMIN")
def category_completers():
    """Q-10: users who attended at least one CONFIRMED workshop in every active subcategory of a main category."""
    main_category_id = request.args.get("category_id", type=int)
    main_categories = query(q.LIST_MAIN_CATEGORIES)
    valid_ids = {c["category_id"] for c in main_categories}
    if main_category_id not in valid_ids:
        main_category_id = None

    rows = query(q.CATEGORY_COMPLETERS_Q10, {"main_category_id": main_category_id})
    return render_template(
        "admin/category_completers.html",
        rows=rows,
        main_categories=main_categories,
        selected_category_id=main_category_id,
    )


@bp.route("/audit-logs")
@role_required("ADMIN")
def audit_logs():
    """NFR-10: read-only viewer for immutable booking & payment status audit logs."""
    table_name = request.args.get("table_name") or None
    if table_name not in VALID_AUDIT_TABLES:
        table_name = None

    new_status = request.args.get("new_status") or None
    if new_status not in VALID_AUDIT_STATUSES:
        new_status = None

    record_id = request.args.get("record_id", type=int)
    page = max(request.args.get("page", 1, type=int), 1)

    filter_params = {
        "table_name": table_name,
        "new_status": new_status,
        "record_id": record_id,
    }
    rows = query(
        q.LIST_AUDIT_LOGS,
        {
            **filter_params,
            "limit": PAGE_SIZE + 1,
            "offset": (page - 1) * PAGE_SIZE,
        },
    )
    total_logs = query(q.COUNT_AUDIT_LOGS, filter_params, one=True)["total"]
    return render_template(
        "admin/audit_logs.html",
        logs=rows[:PAGE_SIZE],
        total_logs=total_logs,
        page=page,
        has_next=len(rows) > PAGE_SIZE,
        table_name=table_name,
        new_status=new_status,
        record_id=record_id,
    )


@bp.route("/users/<int:user_id>/toggle-ban", methods=["POST"])
@role_required("ADMIN")
def toggle_ban(user_id):
    if user_id == g.user_id:
        flash("You cannot ban your own account.", "warning")
        return redirect(url_for(".list_users"))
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
@role_required("ADMIN")
def soft_delete_user(user_id):
    if user_id == g.user_id:
        flash("You cannot delete your own account.", "warning")
        return redirect(url_for(".list_users"))
    updated = execute(q.SOFT_DELETE_USER, (user_id,))
    if updated == 0:
        abort(404)
    flash("User soft-deleted (history preserved).", "success")
    return redirect(url_for(".list_users"))


@bp.route("/applications/<int:application_id>/approve", methods=["POST"])
@role_required("ADMIN")
def approve_application(application_id):
    """FR-16: atomically approve application, promote user to INSTRUCTOR, and create instructors row."""
    expertise = request.form.get("expertise", "").strip() or "General"
    if len(expertise) > 100:
        flash("Expertise must be at most 100 characters.", "danger")
        return redirect(url_for(".list_users"))

    try:
        with transaction() as cur:
            cur.execute(q.APPROVE_APPLICATION, (g.user_id, application_id))
            app_row = cur.fetchone()
            if app_row is None:
                raise _ApprovalAbort("Application not found or already reviewed.")

            cur.execute(q.PROMOTE_USER_TO_INSTRUCTOR, (app_row["user_id"],))
            user_row = cur.fetchone()
            if user_row is None:
                raise _ApprovalAbort("Cannot approve: applicant account is banned or deleted.")

            cur.execute(
                q.INSERT_INSTRUCTOR_FROM_APPLICATION,
                (app_row["user_id"], app_row["background_info"], expertise, app_row["reviewed_at"]),
            )
    except _ApprovalAbort as exc:
        flash(str(exc), "warning")
    except pgerr.UniqueViolation:
        flash("This user already has an instructor profile.", "warning")
    except (pgerr.CheckViolation, pgerr.ForeignKeyViolation) as exc:
        flash(f"Could not approve application: {exc.pgerror or exc}", "danger")
    else:
        flash(
            f"Application #{application_id} approved — {user_row['full_name']} is now an INSTRUCTOR.",
            "success",
        )

    return redirect(url_for(".list_users"))


@bp.route("/applications/<int:application_id>/reject", methods=["POST"])
@role_required("ADMIN")
def reject_application(application_id):
    rejected = execute(q.REJECT_APPLICATION, (g.user_id, application_id))
    if rejected is None:
        flash("Application not found or already reviewed.", "warning")
    else:
        flash(f"Application #{application_id} rejected.", "warning")
    return redirect(url_for(".list_users"))
