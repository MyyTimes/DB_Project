from flask import abort, flash, g, redirect, render_template, request, url_for
from psycopg2 import errors as pgerr

from app.auth import login_required
from app.database import execute, query

from . import bp
from . import queries as q


def _read_form():
    rating = request.form.get("rating", type=int)
    comment = request.form.get("comment", "").strip() or None
    form = {"rating": rating, "comment": comment, "is_anonymous": request.form.get("is_anonymous") == "1"}
    errors = {}

    if rating not in range(1, 6):
        errors["rating"] = "Choose a rating from 1 to 5."
    if comment and len(comment) > 1000:
        errors["comment"] = "At most 1000 characters."

    return form, errors


@bp.route("/")
@login_required
def my_reviews():
    bookings = query(q.MY_ATTENDED_BOOKINGS, (g.user_id,))
    return render_template("reviews/list.html", bookings=bookings)


@bp.route("/new/<int:booking_id>", methods=["GET", "POST"])
@login_required
def write_review(booking_id):
    booking = query(q.REVIEWABLE_BOOKING, (booking_id, g.user_id), one=True)
    if booking is None:
        flash("You can review only your own attended bookings, once per booking.", "warning")
        return redirect(url_for(".my_reviews"))

    form, errors = {}, {}

    if request.method == "POST":
        form, errors = _read_form()

        if not errors:
            try:
                created = execute(q.INSERT_REVIEW, {**form, "booking_id": booking_id, "user_id": g.user_id})
            except pgerr.UniqueViolation:
                flash("You have already reviewed this booking.", "warning")
                return redirect(url_for(".my_reviews"))
            if created is not None:
                flash("Thank you, your review was saved.", "success")
                return redirect(url_for(".my_reviews"))
            errors["rating"] = "This booking can no longer be reviewed."

    return render_template("reviews/form.html", booking=booking, form=form, errors=errors), 400 if errors else 200


@bp.route("/<int:review_id>/edit", methods=["GET", "POST"])
@login_required
def edit_review(review_id):
    review = query(q.GET_MY_REVIEW, (review_id, g.user_id), one=True)
    if review is None:
        abort(404)

    form, errors = review, {}

    if request.method == "POST":
        form, errors = _read_form()

        if not errors:
            execute(q.UPDATE_REVIEW, {**form, "review_id": review_id, "user_id": g.user_id})
            flash("Your review was updated.", "success")
            return redirect(url_for(".my_reviews"))

    return render_template("reviews/form.html", booking=review, form=form, errors=errors, editing=True), 400 if errors else 200


@bp.route("/<int:review_id>/delete", methods=["POST"])
@login_required
def delete_review(review_id):
    if execute(q.DELETE_REVIEW, (review_id, g.user_id)) == 0:
        abort(404)
    flash("Your review was deleted.", "success")
    return redirect(url_for(".my_reviews"))