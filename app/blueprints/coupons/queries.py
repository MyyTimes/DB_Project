"""Raw SQL for the coupons table and Q-04 performance report (owner: Eren Oğuz)."""

LIST_INSTRUCTOR_COUPONS = """
    SELECT c.coupon_id, c.workshop_id, w.title AS workshop_title,
           c.code, c.discount_type, c.discount_value, c.base_price,
           c.usage_limit, c.used_count, c.created_at, c.valid_until,
           CASE WHEN c.valid_until <= NOW()         THEN 'EXPIRED'
                WHEN c.used_count >= c.usage_limit  THEN 'USED UP'
                ELSE 'ACTIVE' END AS state
    FROM coupons c
    JOIN workshops w ON w.workshop_id = c.workshop_id
    WHERE w.instructor_id = %s
    ORDER BY c.created_at DESC, c.coupon_id DESC
"""

LIST_ALL_COUPONS = """
    SELECT c.coupon_id, c.workshop_id, w.title AS workshop_title,
           c.code, c.discount_type, c.discount_value, c.base_price,
           c.usage_limit, c.used_count, c.created_at, c.valid_until,
           CASE WHEN c.valid_until <= NOW()         THEN 'EXPIRED'
                WHEN c.used_count >= c.usage_limit  THEN 'USED UP'
                ELSE 'ACTIVE' END AS state
    FROM coupons c
    JOIN workshops w ON w.workshop_id = c.workshop_id
    ORDER BY c.created_at DESC, c.coupon_id DESC
"""

LIST_INSTRUCTOR_WORKSHOPS = """
    SELECT workshop_id, title, price
    FROM workshops
    WHERE instructor_id = %s AND NOT is_deleted
    ORDER BY title
"""

LIST_ALL_WORKSHOPS = """
    SELECT workshop_id, title, price
    FROM workshops
    WHERE NOT is_deleted
    ORDER BY title
"""

GET_WORKSHOP_PRICE = """
    SELECT workshop_id, instructor_id, price
    FROM workshops
    WHERE workshop_id = %s AND NOT is_deleted
"""

GET_COUPON = """
    SELECT c.coupon_id, c.workshop_id, w.title AS workshop_title, w.instructor_id,
           c.code, c.discount_type, c.discount_value, c.base_price,
           c.usage_limit, c.used_count, c.created_at, c.valid_until
    FROM coupons c
    JOIN workshops w ON w.workshop_id = c.workshop_id
    WHERE c.coupon_id = %s
"""

INSERT_COUPON = """
    INSERT INTO coupons (workshop_id, code, discount_type, discount_value,
                         base_price, usage_limit, valid_until)
    VALUES (%(workshop_id)s, %(code)s, %(discount_type)s, %(discount_value)s,
            %(base_price)s, %(usage_limit)s,
            %(valid_until)s::timestamp AT TIME ZONE 'Europe/Istanbul')
    RETURNING coupon_id
"""

UPDATE_COUPON = """
    UPDATE coupons
    SET usage_limit = %(usage_limit)s,
        valid_until = %(valid_until)s::timestamp AT TIME ZONE 'Europe/Istanbul'
    WHERE coupon_id = %(coupon_id)s
    RETURNING coupon_id
"""

DELETE_COUPON = """
    DELETE FROM coupons
    WHERE coupon_id = %s
"""

# Rezervasyon anında satırı kilitleyen sorgu (Eren Kadir'in transaction bloğu içinde kullanılır)
LOCK_COUPON_FOR_BOOKING = """
    SELECT c.coupon_id, c.workshop_id, c.code, c.discount_type, c.discount_value,
           c.base_price, c.usage_limit, c.used_count, c.valid_until
    FROM coupons c
    WHERE UPPER(c.code) = UPPER(%s)
      AND c.workshop_id = %s
    FOR UPDATE
"""

INCREMENT_COUPON_USED = """
    UPDATE coupons
    SET used_count = used_count + 1
    WHERE coupon_id = %s
    RETURNING coupon_id, used_count
"""

COUPON_PERFORMANCE = """
    SELECT c.coupon_id, c.code, w.title,
           COUNT(b.booking_id) FILTER (WHERE b.status = 'CONFIRMED')                            AS uses,
           COALESCE(SUM(p.amount), 0)                                                           AS revenue,
           COALESCE(SUM(b.list_price - b.final_price) FILTER (WHERE b.status = 'CONFIRMED'), 0) AS total_discount,
           ROUND(c.used_count * 100.0 / c.usage_limit, 2)                                       AS usage_rate_pct,
           CASE WHEN c.valid_until < NOW()          THEN 'EXPIRED'
                WHEN c.used_count >= c.usage_limit  THEN 'USED UP'
                ELSE 'ACTIVE' END                                                               AS state
    FROM coupons c
    JOIN workshops w     ON w.workshop_id = c.workshop_id
    LEFT JOIN bookings b ON b.coupon_id   = c.coupon_id
    LEFT JOIN payments p ON p.booking_id  = b.booking_id AND p.status = 'APPROVED'
    WHERE (%(instructor_id)s::int IS NULL OR w.instructor_id = %(instructor_id)s)
    GROUP BY c.coupon_id, c.code, w.title, c.used_count, c.usage_limit, c.valid_until
    ORDER BY revenue DESC NULLS LAST, c.code
"""