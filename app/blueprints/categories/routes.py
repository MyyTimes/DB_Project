from flask import abort, flash, redirect, render_template, request, url_for
from psycopg2 import errors as pgerr

from app.auth import role_required
from app.database import execute, query

from . import bp
from . import queries as q


def _read_form(valid_parents):
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip() or None
    parent_raw = request.form.get("parent_id", "")
    errors = {}

    if not name:
        errors["name"] = "Name is required."
    elif len(name) > 100:
        errors["name"] = "At most 100 characters."

    parent_id = None
    if parent_raw:
        try:
            parent_id = int(parent_raw)
        except ValueError:
            parent_id = None
        if parent_id not in valid_parents:
            errors["parent_id"] = "Choose a parent from the list."

    return {"name": name, "description": description, "parent_id": parent_id}, errors


@bp.route("/", methods=["GET", "POST"])
@role_required("ADMIN")
def list_categories():
    tree = query(q.CATEGORY_TREE)
    form, errors = {}, {}

    if request.method == "POST":
        form, errors = _read_form({row["category_id"] for row in tree})
        if not errors:
            try:
                execute(q.INSERT_CATEGORY, form)
            except pgerr.UniqueViolation:
                errors["name"] = "A category with this name already exists under the same parent."
            else:
                flash(f"Category \"{form['name']}\" added.", "success")
                return redirect(url_for(".list_categories"))

    return render_template("categories/list.html", tree=tree, form=form, errors=errors), 400 if errors else 200


@bp.route("/<int:category_id>/edit", methods=["GET", "POST"])
@role_required("ADMIN")
def edit_category(category_id):
    category = query(q.GET_CATEGORY, (category_id,), one=True)
    if category is None:
        abort(404)

    tree = query(q.CATEGORY_TREE)
    form, errors = category, {}

    if request.method == "POST":
        form, errors = _read_form({row["category_id"] for row in tree})
        if not errors:
            try:
                updated = execute(q.UPDATE_CATEGORY, {**form, "category_id": category_id})
            except pgerr.UniqueViolation:
                errors["name"] = "A category with this name already exists under the same parent."
            else:
                if updated is None:
                    errors["parent_id"] = "A category cannot be moved under itself or one of its subcategories."
                else:
                    flash("Category updated.", "success")
                    return redirect(url_for(".list_categories"))

    return render_template(
        "categories/edit.html", category=category, tree=tree, form=form, errors=errors
    ), 400 if errors else 200


@bp.route("/<int:category_id>/delete", methods=["POST"])
@role_required("ADMIN")
def delete_category(category_id):
    busy = query(q.CATEGORY_ACTIVE_WORKSHOPS, (category_id,), one=True)["busy"]
    if busy:
        flash(
            f"This category cannot be deleted: {busy} workshop(s) in it or its subcategories "
            "have confirmed bookings that have not finished yet.",
            "danger",
        )
        return redirect(url_for(".list_categories"))
    hidden = execute(q.SOFT_DELETE_SUBTREE, (category_id,))
    if hidden == 0:
        abort(404)
    flash(f"{hidden} categor{'y' if hidden == 1 else 'ies'} hidden. Workshops in them no longer appear in search.", "success")
    return redirect(url_for(".list_categories"))