-- Q-04 · Coupon performance (Eren Oğuz) · FR-12, FR-13
-- Status: discount = bookings.list_price - final_price (price at booking time, not affected by later price changes).
-- Flask:  used by /coupons/report (app/blueprints/coupons/routes.py)
SELECT c.coupon_id, c.code, w.title,
       COUNT(b.booking_id) FILTER (WHERE b.status = 'CONFIRMED')                    AS uses,
       COALESCE(SUM(p.amount), 0)                                                   AS revenue,
       COALESCE(SUM(b.list_price - b.final_price) FILTER (WHERE b.status = 'CONFIRMED'), 0) AS total_discount,
       ROUND(c.used_count * 100.0 / c.usage_limit, 2)                               AS usage_rate_pct,
       CASE WHEN c.valid_until < NOW()          THEN 'EXPIRED'
            WHEN c.used_count >= c.usage_limit  THEN 'USED UP'
            ELSE 'ACTIVE' END                                                       AS state
FROM coupons c
JOIN workshops w     ON w.workshop_id = c.workshop_id
LEFT JOIN bookings b ON b.coupon_id   = c.coupon_id
LEFT JOIN payments p ON p.booking_id  = b.booking_id AND p.status = 'APPROVED'
-- WHERE w.instructor_id = %(instructor_id)s
GROUP BY c.coupon_id, c.code, w.title, c.used_count, c.usage_limit, c.valid_until
ORDER BY revenue DESC NULLS LAST, c.code;