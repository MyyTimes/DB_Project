import random
import string
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from app.audit import log_status_change          

NOW = datetime.now(timezone.utc)
METHODS = ["CREDIT_CARD", "DEBIT_CARD", "WALLET"]


def price_after(price, coupon):
    if coupon is None:
        return price
    _cid, _wid, dtype, value, _limit, _until = coupon
    off = price * value / 100 if dtype == "PERCENT" else value
    # ROUND_HALF_UP = the same rounding as SQL ROUND(), so Ömer's RULE 3 check matches
    return max(Decimal("0.00"), (price - off).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def seed(cur, small=False):
    target = 150 if small else 1500
    cur.execute("""
        SELECT s.session_id, s.capacity, w.workshop_id, w.price, w.instructor_id,
               MIN(m.start_time), MAX(m.end_time)
        FROM sessions s
        JOIN workshops w        ON w.workshop_id = s.workshop_id
        JOIN session_meetings m ON m.session_id  = s.session_id
        GROUP BY s.session_id, s.capacity, w.workshop_id, w.price, w.instructor_id""")
    sessions = cur.fetchall()
    cur.execute("""SELECT user_id FROM users
                   WHERE role <> 'ADMIN' AND NOT is_banned AND NOT is_deleted""")
    users = [r[0] for r in cur.fetchall()]
    cur.execute("""SELECT coupon_id, workshop_id, discount_type, discount_value,
                          usage_limit, valid_until FROM coupons""")
    coupons_by_ws, used = {}, {}
    for c in cur.fetchall():
        coupons_by_ws.setdefault(c[1], []).append(c)
        used[c[0]] = 0

    per_session = target / max(1, len(sessions))
    for sid, cap, wid, price, instr, first_start, last_end in sessions:
        finished, upcoming = last_end < NOW, first_start > NOW
        full = upcoming and random.random() < 0.15                 # Eray's waitlist needs full sessions
        n = cap if full else min(cap, max(0, round(random.gauss(per_session, 2))))
        for uid in random.sample([u for u in users if u != instr], n):
            booked_at = min(first_start - timedelta(days=random.randint(3, 40)),
                            NOW - timedelta(hours=random.randint(1, 72)))   # never in the future
            coupon = None
            if random.random() < 0.2:
                ok = [c for c in coupons_by_ws.get(wid, [])
                      if c[5] > booked_at and used[c[0]] < c[4]]
                coupon = random.choice(ok) if ok else None
            final = price_after(price, coupon)

            if upcoming and not full and random.random() < 0.10:
                status, pay = "PENDING", None
            elif not full and random.random() < 0.12:
                status, pay = "CANCELLED", random.choice(["REJECTED", "REFUNDED"])
            else:
                status, pay = "CONFIRMED", "APPROVED"
            attended = finished and status == "CONFIRMED" and random.random() < 0.95

            cur.execute("""
                INSERT INTO bookings (user_id, session_id, coupon_id, status,
                                      final_price, is_attended, booked_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING booking_id""",
                (uid, sid, coupon[0] if coupon else None, status, final, attended, booked_at))
            bid = cur.fetchone()[0]
            log_status_change(cur, "bookings", bid, None, "PENDING", uid, booked_at)
            if pay is None:
                continue

            paid_at = booked_at + timedelta(minutes=random.randint(1, 30))
            first_pay = "REJECTED" if pay == "REJECTED" else "APPROVED"
            cur.execute("""
                INSERT INTO payments (booking_id, amount, payment_method, status, paid_at)
                VALUES (%s, %s, %s, %s, %s) RETURNING payment_id""",
                (bid, final, random.choice(METHODS), pay, paid_at))
            pid = cur.fetchone()[0]
            log_status_change(cur, "payments", pid, None, first_pay, uid, paid_at)
            log_status_change(cur, "bookings", bid, "PENDING",
                              "CONFIRMED" if first_pay == "APPROVED" else "CANCELLED",
                              None, paid_at)
            if pay == "REFUNDED":                                     # cancelled later by the user
                cancel_at = min(paid_at + (first_start - paid_at) / 2, NOW)
                log_status_change(cur, "bookings", bid, "CONFIRMED", "CANCELLED", uid, cancel_at)
                log_status_change(cur, "payments", pid, "APPROVED", "REFUNDED", None, cancel_at)
            if coupon and first_pay == "APPROVED":                   # a used coupon is not returned 
                used[coupon[0]] += 1

    # certificates for attended bookings, issued the day after the last meeting
    cur.execute("""SELECT b.booking_id, MAX(m.end_time)
                   FROM bookings b JOIN session_meetings m ON m.session_id = b.session_id
                   WHERE b.is_attended GROUP BY b.booking_id ORDER BY b.booking_id""")
    attended_rows = cur.fetchall()
    for bid, ended in random.sample(attended_rows, min(len(attended_rows), 70 if small else 700)):
        code = "".join(random.choices(string.ascii_uppercase + string.digits, k=12))
        cur.execute("""INSERT INTO certificates (booking_id, certificate_code, issued_at)
                       VALUES (%s, %s, %s)""", (bid, code, min(ended + timedelta(days=1), NOW)))

    # make the stored counters match the rows (set-based, so they are always right)
    cur.execute("""
        UPDATE sessions s SET remaining_capacity = s.capacity - a.active
        FROM (SELECT session_id, COUNT(*) AS active FROM bookings
              WHERE status IN ('PENDING', 'CONFIRMED') GROUP BY session_id) a
        WHERE a.session_id = s.session_id""")
    cur.execute("""
        UPDATE coupons c SET used_count = u.n
        FROM (SELECT b.coupon_id, COUNT(*) AS n
              FROM bookings b JOIN payments p ON p.booking_id = b.booking_id
              WHERE b.coupon_id IS NOT NULL AND p.status IN ('APPROVED', 'REFUNDED')
              GROUP BY b.coupon_id) u
        WHERE u.coupon_id = c.coupon_id""")