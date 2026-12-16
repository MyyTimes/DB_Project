from decimal import Decimal

from flask import render_template, request

from app.auth import role_required
from app.database import query

from . import bp
from . import queries as q


@bp.route("/revenue")
@role_required("ADMIN")
def revenue():
    raw_month = request.args.get("month", "").strip()
    raw_cat = request.args.get("category_id", "").strip()

    selected_month = raw_month if raw_month else None
    selected_category_id = int(raw_cat) if raw_cat.isdigit() else None

    rows = query(
        q.MONTHLY_REVENUE,
        {"month": selected_month, "category_id": selected_category_id},
    )
    months = query(q.LIST_REVENUE_MONTHS)
    categories = query(q.LIST_REVENUE_CATEGORIES)

    totals = {
        "bookings": sum((r["approved_bookings"] for r in rows), 0),
        "coupon_bookings": sum((r["coupon_used_bookings"] for r in rows), 0),
        "gross": sum((r["gross_revenue_try"] for r in rows), Decimal("0.00")),
        "refunded": sum((r["refunded_amount_try"] for r in rows), Decimal("0.00")),
        "net": sum((r["net_revenue_try"] for r in rows), Decimal("0.00")),
    }

    return render_template(
        "reports/revenue.html",
        rows=rows,
        months=months,
        categories=categories,
        selected_month=selected_month,
        selected_category_id=selected_category_id,
        totals=totals,
    )