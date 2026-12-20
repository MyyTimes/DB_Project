from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from flask import abort, flash, g, redirect, render_template, request, url_for
from psycopg2 import errors as pgerr

from app.auth import role_required
from app.database import execute, query

from . import bp
from . import queries as q

TURKEY = timezone(timedelta(hours=3))

def _instructor_workshops():
    if g.role == "ADMIN":
        return query(q.LIST_ALL_WORKSHOPS)
    return query(q.LIST_INSTRUCTOR_WORKSHOPS, (g.user_id,))


def _parse_valid_until(raw_dt: str):
    if not raw_dt:
        return None
    try:
        dt = datetime.fromisoformat(raw_dt)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=TURKEY)
        return dt
    except ValueError:
        return None


@bp.route("/")
@role_required("INSTRUCTOR", "ADMIN")
def list_coupons():
    if g.role == "ADMIN":
        coupons = query(q.LIST_ALL_COUPONS)
    else:
        coupons = query(q.LIST_INSTRUCTOR_COUPONS, (g.user_id,))
    return render_template("coupons/list.html", coupons=coupons)


@bp.route("/new", methods=["GET", "POST"])
@role_required("INSTRUCTOR", "ADMIN")
def create_coupon():
    workshops = _instructor_workshops()
    form, errors = {}, {}

    if request.method == "POST":
        code = request.form.get("code", "").strip().upper()
        discount_type = request.form.get("discount_type", "").strip()
        raw_workshop_id = request.form.get("workshop_id", "").strip()
        raw_discount_val = request.form.get("discount_value", "").strip()
        raw_usage_limit = request.form.get("usage_limit", "").strip()
        raw_valid_until = request.form.get("valid_until", "").strip()

        form = {
            "workshop_id": raw_workshop_id,
            "code": code,
            "discount_type": discount_type,
            "discount_value": raw_discount_val,
            "usage_limit": raw_usage_limit,
            "valid_until": raw_valid_until,
        }

        workshop = None
        if not raw_workshop_id.isdigit():
            errors["workshop_id"] = "Please select a valid workshop."
        else:
            workshop = query(q.GET_WORKSHOP_PRICE, (int(raw_workshop_id),), one=True)
            if workshop is None or (g.role != "ADMIN" and workshop["instructor_id"] != g.user_id):
                errors["workshop_id"] = "Workshop not found or access denied."

        if not code or len(code) > 30:
            errors["code"] = "Code is required (max 30 characters)."

        if discount_type not in ("PERCENT", "FIXED"):
            errors["discount_type"] = "Select PERCENT or FIXED."

        try:
            discount_value = Decimal(raw_discount_val)
            if discount_value <= 0:
                errors["discount_value"] = "Discount must be greater than 0."
            elif discount_type == "PERCENT" and discount_value > 100:
                errors["discount_value"] = "Percentage cannot exceed 100%."
            elif discount_type == "FIXED" and workshop and discount_value > workshop["price"]:
                errors["discount_value"] = f"Fixed discount cannot exceed workshop price ({workshop['price']} TRY)."
        except (InvalidOperation, ValueError):
            errors["discount_value"] = "Enter a valid number."

        if not raw_usage_limit.isdigit() or int(raw_usage_limit) < 1:
            errors["usage_limit"] = "Usage limit must be at least 1."

        valid_until = _parse_valid_until(raw_valid_until)
        if valid_until is None or valid_until <= datetime.now(TURKEY):
            errors["valid_until"] = "Expiration date must be in the future."

        if not errors:
            try:
                execute(
                    q.INSERT_COUPON,
                    {
                        "workshop_id": workshop["workshop_id"],
                        "code": code,
                        "discount_type": discount_type,
                        "discount_value": discount_value,
                        "base_price": workshop["price"],
                        "usage_limit": int(raw_usage_limit),
                        "valid_until": valid_until.replace(tzinfo=None),
                    },
                )
            except pgerr.UniqueViolation:
                errors["code"] = "This coupon code already exists."
            except pgerr.CheckViolation as exc:
                errors["discount_value"] = f"Database constraint failed: {exc.diag.constraint_name}"
            else:
                flash(f"Coupon '{code}' created (locked to {workshop['price']} TRY base price).", "success")
                return redirect(url_for(".list_coupons"))

    return (
        render_template("coupons/form.html", form=form, errors=errors, workshops=workshops, coupon=None),
        400 if errors else 200,
    )


@bp.route("/<int:coupon_id>/edit", methods=["GET", "POST"])
@role_required("INSTRUCTOR", "ADMIN")
def edit_coupon(coupon_id):
    coupon = query(q.GET_COUPON, (coupon_id,), one=True)
    if coupon is None:
        abort(404)
    if g.role != "ADMIN" and coupon["instructor_id"] != g.user_id:
        abort(403)

    form = {
        "usage_limit": coupon["usage_limit"],
        "valid_until": coupon["valid_until"].astimezone(TURKEY).strftime("%Y-%m-%dT%H:%M"),
    }
    errors = {}

    if request.method == "POST":
        raw_usage_limit = request.form.get("usage_limit", "").strip()
        raw_valid_until = request.form.get("valid_until", "").strip()
        form = {"usage_limit": raw_usage_limit, "valid_until": raw_valid_until}

        if not raw_usage_limit.isdigit() or int(raw_usage_limit) < max(1, coupon["used_count"]):
            errors["usage_limit"] = f"Usage limit must be at least {max(1, coupon['used_count'])} (already used {coupon['used_count']} times)."

        valid_until = _parse_valid_until(raw_valid_until)
        if valid_until is None or valid_until <= coupon["created_at"]:
            errors["valid_until"] = "Expiration date must be after the coupon's creation date."

        if not errors:
            try:
                execute(
                    q.UPDATE_COUPON,
                    {
                        "coupon_id": coupon_id,
                        "usage_limit": int(raw_usage_limit),
                        "valid_until": valid_until.replace(tzinfo=None),
                    },
                )
            except pgerr.CheckViolation:
                errors["usage_limit"] = "Invalid limit or expiration date constraint."
            else:
                flash(f"Coupon '{coupon['code']}' updated.", "success")
                return redirect(url_for(".list_coupons"))

    return (
        render_template("coupons/form.html", form=form, errors=errors, workshops=[], coupon=coupon),
        400 if errors else 200,
    )


@bp.route("/<int:coupon_id>/delete", methods=["POST"])
@role_required("INSTRUCTOR", "ADMIN")
def delete_coupon(coupon_id):
    coupon = query(q.GET_COUPON, (coupon_id,), one=True)
    if coupon is None:
        abort(404)
    if g.role != "ADMIN" and coupon["instructor_id"] != g.user_id:
        abort(403)

    try:
        execute(q.DELETE_COUPON, (coupon_id,))
    except pgerr.ForeignKeyViolation:
        flash(
            f"Coupon '{coupon['code']}' has already been used in bookings and cannot be deleted (FK constraint).",
            "danger",
        )
        return redirect(url_for(".list_coupons"))

    flash(f"Coupon '{coupon['code']}' deleted.", "success")
    return redirect(url_for(".list_coupons"))

@bp.route("/report")
@role_required("INSTRUCTOR", "ADMIN")
def coupon_report():
    instructor_id = None if g.role == "ADMIN" else g.user_id
    rows = query(q.COUPON_PERFORMANCE, {"instructor_id": instructor_id})
    return render_template("coupons/report.html", rows=rows)