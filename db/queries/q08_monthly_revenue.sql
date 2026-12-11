-- Q-08 · Monthly revenue report by category (Eren Oğuz)
-- Related FRs: FR-09, FR-13, FR-15
-- Summarizes monthly approved revenue, refunded amounts, net revenue, booking counts,
-- coupon usage rate, and average ticket size across workshop categories.
-- Run: docker exec -i fabersql-db psql -U fabersql_owner -d fabersql < db/queries/q08_monthly_revenue.sql

SELECT
    TO_CHAR(DATE_TRUNC('month', p.paid_at), 'YYYY-MM')                      AS revenue_month,
    c.name                                                                  AS category_name,
    COUNT(DISTINCT b.booking_id) FILTER (WHERE p.status = 'APPROVED')       AS approved_bookings,
    COUNT(DISTINCT b.booking_id) FILTER (
        WHERE p.status = 'APPROVED' AND b.coupon_id IS NOT NULL
    )                                                                       AS coupon_used_bookings,
    COALESCE(SUM(p.amount) FILTER (WHERE p.status = 'APPROVED'), 0.00)      AS gross_revenue_try,
    COALESCE(SUM(p.amount) FILTER (WHERE p.status = 'REFUNDED'), 0.00)      AS refunded_amount_try,
    COALESCE(
        SUM(
            CASE
                WHEN p.status = 'APPROVED' THEN p.amount
                WHEN p.status = 'REFUNDED' THEN -p.amount
                ELSE 0
            END
        ),
        0.00
    )                                                                       AS net_revenue_try,
    COALESCE(
        ROUND(AVG(p.amount) FILTER (WHERE p.status = 'APPROVED'), 2),
        0.00
    )                                                                       AS avg_ticket_try
FROM payments p
JOIN bookings b   ON b.booking_id = p.booking_id
JOIN sessions s   ON s.session_id = b.session_id
JOIN workshops w  ON w.workshop_id = s.workshop_id
JOIN categories c ON c.category_id = w.category_id
WHERE p.status IN ('APPROVED', 'REFUNDED')
GROUP BY DATE_TRUNC('month', p.paid_at), c.category_id, c.name
ORDER BY revenue_month DESC, net_revenue_try DESC;