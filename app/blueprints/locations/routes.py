from flask import abort, flash, redirect, render_template, request, url_for
from psycopg2 import errors as pgerr

from app.auth import role_required
from app.database import execute, query

from . import bp
from . import queries as q

# column -> max length (same as VARCHAR sizes in db/init/06_locations.sql)
FIELDS = {"venue_name": 100, "city": 50, "district": 50, "address": 255}


def _read_form():
    data = {name: request.form.get(name, "").strip() for name in FIELDS}
    errors = {}
    for name, max_len in FIELDS.items():
        if not data[name]:
            errors[name] = "This field is required."
        elif len(data[name]) > max_len:
            errors[name] = f"At most {max_len} characters."
    return data, errors


@bp.route("/")
def list_locations():
    city = request.args.get("city") or None
    return render_template(
        "locations/list.html",
        locations=query(q.LIST_LOCATIONS, {"city": city}),
        cities=[row["city"] for row in query(q.LIST_CITIES)],
        city=city,
    )


# Instructors may add the venue they teach at; changing or deleting a shared venue is for admins.
@bp.route("/new", methods=["GET", "POST"])
@role_required("INSTRUCTOR", "ADMIN")
def create_location():
    form, errors = {}, {}
    if request.method == "POST":
        form, errors = _read_form()
        if not errors:
            try:
                execute(q.INSERT_LOCATION, form)
            except pgerr.UniqueViolation:
                errors["venue_name"] = "This venue is already registered at this address."
            else:
                flash(f"Location \"{form['venue_name']}\" added.", "success")
                return redirect(url_for(".list_locations"))
    return render_template("locations/form.html", form=form, errors=errors, location=None), 400 if errors else 200


@bp.route("/<int:location_id>/edit", methods=["GET", "POST"])
@role_required("ADMIN")
def edit_location(location_id):
    location = query(q.GET_LOCATION, (location_id,), one=True)
    if location is None:
        abort(404)

    form, errors = location, {}
    if request.method == "POST":
        form, errors = _read_form()
        if not errors:
            try:
                execute(q.UPDATE_LOCATION, {**form, "location_id": location_id})
            except pgerr.UniqueViolation:
                errors["venue_name"] = "Another venue with this name is already registered at this address."
            else:
                flash("Location updated.", "success")
                return redirect(url_for(".list_locations"))
    return render_template("locations/form.html", form=form, errors=errors, location=location), 400 if errors else 200


@bp.route("/<int:location_id>/delete", methods=["POST"])
@role_required("ADMIN")
def delete_location(location_id):
    try:
        deleted = execute(q.DELETE_LOCATION, (location_id,))
    except pgerr.ForeignKeyViolation:
        flash("This location hosts sessions, so it cannot be deleted. Move or delete those sessions first.", "danger")
        return redirect(url_for(".list_locations"))
    if deleted == 0:
        abort(404)
    flash("Location deleted.", "success")
    return redirect(url_for(".list_locations"))
