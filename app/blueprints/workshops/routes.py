from decimal import Decimal, InvalidOperation

from flask import abort, current_app, flash, g, redirect, render_template, request, url_for
from psycopg2 import errors as pgerr

from app.auth import role_required
from app.database import execute, query, transaction

from . import bp
from . import queries as q

PAGE = 20


def _read_workshop_form(categories):
    valid_cat_ids = {str(c["category_id"]) for c in categories}
    raw_cat = request.form.get("category_id", "").strip()
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    raw_price = request.form.get("price", "").strip()
    raw_duration = request.form.get("duration_minutes", "").strip()

    form = {
        "category_id": raw_cat,
        "title": title,
        "description": description,
        "price": raw_price,
        "duration_minutes": raw_duration,
    }
    errors = {}

    if raw_cat not in valid_cat_ids:
        errors["category_id"] = "Please select a valid category."

    if not title:
        errors["title"] = "Title is required."
    elif len(title) > 150:
        errors["title"] = "Title cannot exceed 150 characters."

    if not description:
        errors["description"] = "Description is required."

    try:
        price = Decimal(raw_price)
        if price < 0:
            errors["price"] = "Price cannot be negative."
    except (InvalidOperation, ValueError):
        errors["price"] = "Enter a valid price (e.g. 450.00)."
        price = None

    if not raw_duration.isdigit() or int(raw_duration) <= 0:
        errors["duration_minutes"] = "Duration must be a positive number of minutes."
        duration = None
    else:
        duration = int(raw_duration)

    cleaned = None
    if not errors:
        cleaned = {
            "category_id": int(raw_cat),
            "title": title,
            "description": description,
            "price": price,
            "duration_minutes": duration,
        }
    return form, errors, cleaned


def _check_owner_or_admin(workshop):
    if workshop is None:
        abort(404)
    if g.role != "ADMIN" and workshop["instructor_id"] != g.user_id:
        abort(403)


@bp.route("/")
def list_workshops():
    page = max(request.args.get("page", 1, type=int), 1)
    category_id = request.args.get("category_id", type=int)
    sort = request.args.get("sort", "upcoming").strip()
    if sort not in q.WORKSHOP_SORT_SQL:
        sort = "upcoming"

    sql = q.LIST_WORKSHOPS_TEMPLATE.format(order_by=q.WORKSHOP_SORT_SQL[sort])
    rows = query(
        sql,
        {
            "category_id": category_id,
            "limit": PAGE + 1,
            "offset": (page - 1) * PAGE,
        },
    )
    categories = query(q.LIST_CATEGORIES)
    total_count = rows[0]["total_count"] if rows else 0

    return render_template(
        "workshops/list.html",
        workshops=rows[:PAGE],
        categories=categories,
        selected_category=category_id,
        sort=sort,
        total_count=total_count,
        page=page,
        has_next=len(rows) > PAGE,
    )


@bp.route("/<int:workshop_id>")
def workshop_detail(workshop_id):
    workshop = query(q.GET_WORKSHOP_DETAIL, (workshop_id,), one=True)
    if workshop is None:
        abort(404)

    media = query(q.LIST_WORKSHOP_MEDIA, (workshop_id,))

    
    try:
        sessions = query(q.LIST_WORKSHOP_SESSIONS, (workshop_id,))
    except Exception:
        current_app.logger.warning("Could not load sessions for workshop %s", workshop_id)
        sessions = []

    try:
        reviews = query(q.LIST_WORKSHOP_REVIEWS, (workshop_id,))
    except Exception:
        current_app.logger.warning("Could not load reviews for workshop %s", workshop_id)
        reviews = []

    is_owner = g.user_id is not None and (g.role == "ADMIN" or g.user_id == workshop["instructor_id"])

    return render_template(
        "workshops/detail.html",
        workshop=workshop,
        media=media,
        sessions=sessions,
        reviews=reviews,
        is_owner=is_owner,
    )


@bp.route("/new", methods=["GET", "POST"])
@role_required("INSTRUCTOR", "ADMIN")
def create_workshop():
    categories = query(q.LIST_CATEGORIES)
    # An admin has no instructor profile, so they create the workshop for a chosen instructor.
    instructors = query(q.LIST_ACTIVE_INSTRUCTORS) if g.role == "ADMIN" else []
    form, errors = {}, {}

    if request.method == "POST":
        form, errors, cleaned = _read_workshop_form(categories)

        instructor_id = g.user_id
        if g.role == "ADMIN":
            raw_instructor = request.form.get("instructor_id", "").strip()
            form["instructor_id"] = raw_instructor
            if raw_instructor not in {str(i["user_id"]) for i in instructors}:
                errors["instructor_id"] = "Please select an instructor."
            else:
                instructor_id = int(raw_instructor)

        if not errors:
            try:
                row = execute(q.INSERT_WORKSHOP, {**cleaned, "instructor_id": instructor_id})
            except pgerr.CheckViolation as exc:
                errors["title"] = f"Constraint error: {exc.diag.constraint_name}"
            except pgerr.ForeignKeyViolation:
                # fk_workshops_instructor: the owner must have an instructor profile
                errors["instructor_id"] = "This account has no instructor profile, so it cannot own a workshop."
            else:
                flash("Workshop created! You can now add cover photos or videos below.", "success")
                return redirect(url_for(".edit_workshop", workshop_id=row["workshop_id"]))

    return (
        render_template("workshops/form.html", form=form, errors=errors, categories=categories,
                        instructors=instructors, workshop=None, media=[]),
        400 if errors else 200,
    )


@bp.route("/<int:workshop_id>/edit", methods=["GET", "POST"])
@role_required("INSTRUCTOR", "ADMIN")
def edit_workshop(workshop_id):
    workshop = query(q.GET_WORKSHOP_FOR_EDIT, (workshop_id,), one=True)
    _check_owner_or_admin(workshop)

    categories = query(q.LIST_CATEGORIES)
    media = query(q.LIST_WORKSHOP_MEDIA, (workshop_id,))
    form = dict(workshop)
    errors = {}

    if request.method == "POST":
        form, errors, cleaned = _read_workshop_form(categories)
        if not errors:
            try:
                execute(q.UPDATE_WORKSHOP, {**cleaned, "workshop_id": workshop_id})
            except pgerr.CheckViolation as exc:
                errors["title"] = f"Constraint error: {exc.diag.constraint_name}"
            else:
                flash("Workshop updated.", "success")
                return redirect(url_for(".workshop_detail", workshop_id=workshop_id))

    return (
        render_template("workshops/form.html", form=form, errors=errors, categories=categories, workshop=workshop, media=media),
        400 if errors else 200,
    )


@bp.route("/<int:workshop_id>/delete", methods=["POST"])
@role_required("INSTRUCTOR", "ADMIN")
def delete_workshop(workshop_id):
    workshop = query(q.GET_WORKSHOP_FOR_EDIT, (workshop_id,), one=True)
    _check_owner_or_admin(workshop)
    if query(q.WORKSHOP_HAS_ACTIVE_BOOKINGS, (workshop_id,), one=True)["busy"]:
        flash(
            "This workshop has groups with confirmed bookings that have not finished yet, "
            "so it cannot be deleted. Cancel or finish those groups first.",
            "danger",
        )
        return redirect(url_for(".workshop_detail", workshop_id=workshop_id))
    execute(q.SOFT_DELETE_WORKSHOP, (workshop_id,))
    flash(f"Workshop '{workshop['title']}' archived (soft deleted).", "success")
    return redirect(url_for(".list_workshops"))




@bp.route("/<int:workshop_id>/media/add", methods=["POST"])
@role_required("INSTRUCTOR", "ADMIN")
def add_media(workshop_id):
    workshop = query(q.GET_WORKSHOP_FOR_EDIT, (workshop_id,), one=True)
    _check_owner_or_admin(workshop)

    media_url = request.form.get("media_url", "").strip()
    media_type = request.form.get("media_type", "IMAGE").strip().upper()
    is_thumbnail = request.form.get("is_thumbnail") == "1"

    if not media_url or not (media_url.startswith("http://") or media_url.startswith("https://")):
        flash("Please enter a valid http(s) media URL.", "danger")
        return redirect(url_for(".edit_workshop", workshop_id=workshop_id))

    if media_type not in ("IMAGE", "VIDEO"):
        media_type = "IMAGE"

    try:
        with transaction() as cur:
            if is_thumbnail:
                cur.execute(q.CLEAR_WORKSHOP_THUMBNAIL, (workshop_id,))
            cur.execute(
                q.INSERT_WORKSHOP_MEDIA,
                {
                    "workshop_id": workshop_id,
                    "media_url": media_url,
                    "media_type": media_type,
                    "is_thumbnail": is_thumbnail,
                },
            )
    except pgerr.UniqueViolation:
        flash("This media URL is already attached to this workshop.", "warning")
    else:
        flash("Media added.", "success")

    return redirect(url_for(".edit_workshop", workshop_id=workshop_id))


@bp.route("/<int:workshop_id>/media/thumbnail", methods=["POST"])
@role_required("INSTRUCTOR", "ADMIN")
def set_thumbnail(workshop_id):
    workshop = query(q.GET_WORKSHOP_FOR_EDIT, (workshop_id,), one=True)
    _check_owner_or_admin(workshop)

    media_url = request.form.get("media_url", "").strip()
    with transaction() as cur:
        cur.execute(q.CLEAR_WORKSHOP_THUMBNAIL, (workshop_id,))
        cur.execute(q.SET_WORKSHOP_THUMBNAIL, {"workshop_id": workshop_id, "media_url": media_url})

    flash("Cover image updated.", "success")
    return redirect(url_for(".edit_workshop", workshop_id=workshop_id))


@bp.route("/<int:workshop_id>/media/delete", methods=["POST"])
@role_required("INSTRUCTOR", "ADMIN")
def delete_media(workshop_id):
    workshop = query(q.GET_WORKSHOP_FOR_EDIT, (workshop_id,), one=True)
    _check_owner_or_admin(workshop)

    media_url = request.form.get("media_url", "").strip()
    execute(q.DELETE_WORKSHOP_MEDIA, (workshop_id, media_url))
    flash("Media removed.", "success")
    return redirect(url_for(".edit_workshop", workshop_id=workshop_id))