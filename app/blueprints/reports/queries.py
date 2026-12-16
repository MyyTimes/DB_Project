"""Raw SQL for Q-08 monthly revenue report (owner: Eren Oğuz)."""

MONTHLY_REVENUE = """
    SELECT
        TO_CHAR(DATE_TRUNC('month', p.paid_at), 'YYYY-MM')                      AS revenue_month,
        c.name                                                                  AS category_name,
        COUNT(DISTINCT b.booking_id) FILTER (WHERE p.status = 'APPROVED')       AS approved_bookings,
        COUNT(DISTINCT b.booking_id) FILTER (
            WHERE p.status = 'APPROVED' AND b.coupon_id IS NOT NULL
        )                                                                       AS coupon_used_bookings,
        COALESCE(SUM(p.amount), 0.00)                                           AS gross_revenue_try,
        COALESCE(SUM(p.amount) FILTER (WHERE p.status = 'REFUNDED'), 0.00)      AS refunded_amount_try,
        COALESCE(SUM(p.amount) FILTER (WHERE p.status = 'APPROVED'), 0.00)      AS net_revenue_try,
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
      AND (%(month)s::text IS NULL OR TO_CHAR(DATE_TRUNC('month', p.paid_at), 'YYYY-MM') = %(month)s)
      AND (%(category_id)s::int IS NULL OR c.category_id = %(category_id)s)
    GROUP BY DATE_TRUNC('month', p.paid_at), c.category_id, c.name
    ORDER BY revenue_month DESC, net_revenue_try DESC
"""

LIST_REVENUE_MONTHS = """
    SELECT DISTINCT TO_CHAR(DATE_TRUNC('month', p.paid_at), 'YYYY-MM') AS revenue_month
    FROM payments p
    WHERE p.status IN ('APPROVED', 'REFUNDED')
    ORDER BY revenue_month DESC
"""

LIST_REVENUE_CATEGORIES = """
    SELECT DISTINCT c.category_id, c.name
    FROM payments p
    JOIN bookings b   ON b.booking_id = p.booking_id
    JOIN sessions s   ON s.session_id = b.session_id
    JOIN workshops w  ON w.workshop_id = s.workshop_id
    JOIN categories c ON c.category_id = w.category_id
    WHERE p.status IN ('APPROVED', 'REFUNDED')
    ORDER BY c.name
"""