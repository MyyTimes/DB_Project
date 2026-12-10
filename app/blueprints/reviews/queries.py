MY_ATTENDED_BOOKINGS = """
    SELECT b.booking_id, w.workshop_id, w.title, s.group_name,
           r.review_id, r.rating, r.comment, r.is_anonymous,
           r.created_at AT TIME ZONE 'Europe/Istanbul' AS created_local
    FROM bookings b
    JOIN sessions s  ON s.session_id = b.session_id
    JOIN workshops w ON w.workshop_id = s.workshop_id
    LEFT JOIN reviews r ON r.booking_id = b.booking_id
    WHERE b.user_id = %s
      AND b.status = 'CONFIRMED'
      AND b.is_attended
    ORDER BY r.review_id IS NOT NULL, b.booking_id DESC
"""

REVIEWABLE_BOOKING = """
    SELECT b.booking_id, w.title, s.group_name
    FROM bookings b
    JOIN sessions s  ON s.session_id = b.session_id
    JOIN workshops w ON w.workshop_id = s.workshop_id
    WHERE b.booking_id = %s
      AND b.user_id = %s
      AND b.status = 'CONFIRMED'
      AND b.is_attended
      AND NOT EXISTS (SELECT 1 FROM reviews r WHERE r.booking_id = b.booking_id)
"""

INSERT_REVIEW = """
    INSERT INTO reviews (booking_id, rating, comment, is_anonymous)
    SELECT b.booking_id, %(rating)s, %(comment)s, %(is_anonymous)s
    FROM bookings b
    WHERE b.booking_id = %(booking_id)s
      AND b.user_id = %(user_id)s
      AND b.status = 'CONFIRMED'
      AND b.is_attended
    RETURNING review_id
"""

DELETE_REVIEW = """
    DELETE FROM reviews r
    USING bookings b
    WHERE r.review_id = %s
      AND b.booking_id = r.booking_id
      AND b.user_id = %s
"""

GET_MY_REVIEW = """
    SELECT r.review_id, r.rating, r.comment, r.is_anonymous, w.title, s.group_name
    FROM reviews r
    JOIN bookings b  ON b.booking_id = r.booking_id
    JOIN sessions s  ON s.session_id = b.session_id
    JOIN workshops w ON w.workshop_id = s.workshop_id
    WHERE r.review_id = %s
      AND b.user_id = %s
"""

UPDATE_REVIEW = """
    UPDATE reviews r
    SET rating = %(rating)s,
        comment = %(comment)s,
        is_anonymous = %(is_anonymous)s
    FROM bookings b
    WHERE r.review_id = %(review_id)s
      AND b.booking_id = r.booking_id
      AND b.user_id = %(user_id)s
"""