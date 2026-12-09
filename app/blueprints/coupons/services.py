"""Booking-time coupon locking, validation, and discount calculation (EO-4).

Usage by Bookings module (Eren Kadir) inside `with transaction() as cur:`:

    from app.blueprints.coupons.services import CouponError, lock_and_apply_coupon

    with transaction() as cur:
        # 1. Lock session & check capacity ...
        # 2. If user entered a coupon code:
        coupon_result = lock_and_apply_coupon(
            cur,
            code=coupon_code,
            workshop_id=workshop_id,
            list_price=workshop_price,
        )
        final_price = coupon_result["final_price"]
        coupon_id = coupon_result["coupon_id"]
        # 3. Insert into bookings (...)
"""
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP

from . import queries as q


class CouponError(ValueError):
    """Raised when a coupon code is invalid, expired, exhausted, or mismatched."""


def lock_and_apply_coupon(cur, code: str, workshop_id: int, list_price: Decimal) -> dict:
    """Lock the coupon row with SELECT ... FOR UPDATE, validate all rules,
    increment used_count, and return the final price.

    Must be called inside an active `with transaction() as cur:` block.
    """
    clean_code = (code or "").strip().upper()
    if not clean_code:
        raise CouponError("Coupon code cannot be empty.")

    cur.execute(q.LOCK_COUPON_FOR_BOOKING, (clean_code, workshop_id))
    coupon = cur.fetchone()
    if coupon is None:
        raise CouponError("Invalid coupon code for this workshop.")

    now = datetime.now(timezone.utc)
    if coupon["valid_until"] <= now:
        raise CouponError("This coupon has expired.")

    if coupon["used_count"] >= coupon["usage_limit"]:
        raise CouponError("This coupon has reached its usage limit.")

    # EO-1 kuralı: indirim kuponun oluşturulduğu andaki base_price üzerinden hesaplanır
    base_price = Decimal(str(coupon["base_price"]))
    discount_val = Decimal(str(coupon["discount_value"]))
    current_price = Decimal(str(list_price))

    if coupon["discount_type"] == "PERCENT":
        discount_amount = (base_price * discount_val / Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    else:
        discount_amount = discount_val

    final_price = max(Decimal("0.00"), (current_price - discount_amount).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    ))

    cur.execute(q.INCREMENT_COUPON_USED, (coupon["coupon_id"],))

    return {
        "coupon_id": coupon["coupon_id"],
        "code": coupon["code"],
        "discount_amount": discount_amount,
        "final_price": final_price,
    }