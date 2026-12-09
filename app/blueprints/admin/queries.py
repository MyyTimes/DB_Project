"""Raw SQL queries for the admin blueprint (FR-16, Q-05)."""

LIST_USERS = """
SELECT user_id, full_name, email, phone_number, role, is_banned, is_deleted, created_at
FROM users
WHERE (%(role)s IS NULL OR role = %(role)s)
  AND (%(show_deleted)s = TRUE OR is_deleted = FALSE)
ORDER BY created_at DESC, user_id DESC;
"""

GET_USER = """
SELECT user_id, full_name, email, role, is_banned, is_deleted
FROM users
WHERE user_id = %s;
"""

SET_USER_BAN = """
UPDATE users
SET is_banned = %s
WHERE user_id = %s AND is_deleted = FALSE;
"""

SOFT_DELETE_USER = """
UPDATE users
SET is_deleted = TRUE
WHERE user_id = %s AND is_deleted = FALSE;
"""

PENDING_APPLICATIONS_Q05 = """
SELECT
    ia.application_id,
    u.user_id,
    u.full_name,
    u.email,
    ia.background_info,
    ia.submitted_at,
    (
        SELECT COUNT(*)
        FROM bookings b
        WHERE b.user_id = ia.user_id
          AND b.status = 'CONFIRMED'
          AND b.is_attended = TRUE
    ) AS attended_workshops,
    (
        SELECT COUNT(*)
        FROM instructor_applications prev
        WHERE prev.user_id = ia.user_id
          AND prev.status = 'REJECTED'
    ) AS prior_rejections,
    (
        SELECT ROUND(AVG(r.rating), 2)
        FROM reviews r
        JOIN bookings b ON b.booking_id = r.booking_id
        WHERE b.user_id = ia.user_id
    ) AS avg_review_rating
FROM instructor_applications ia
JOIN users u ON u.user_id = ia.user_id
WHERE ia.status = 'PENDING'
  AND u.is_banned = FALSE
  AND u.is_deleted = FALSE
ORDER BY ia.submitted_at ASC;
"""

APPROVE_APPLICATION = """
UPDATE instructor_applications
SET status      = 'APPROVED',
    reviewed_by = %s,
    reviewed_at = NOW()
WHERE application_id = %s
  AND status = 'PENDING'
RETURNING application_id, user_id, background_info, reviewed_at;
"""

PROMOTE_USER_TO_INSTRUCTOR = """
UPDATE users
SET role = 'INSTRUCTOR'
WHERE user_id = %s
  AND is_deleted = FALSE
  AND is_banned = FALSE
RETURNING user_id, full_name;
"""

INSERT_INSTRUCTOR_FROM_APPLICATION = """
INSERT INTO instructors (user_id, bio, expertise, approved_at)
VALUES (%s, %s, %s, %s)
RETURNING user_id;
"""

REJECT_APPLICATION = """
UPDATE instructor_applications
SET status      = 'REJECTED',
    reviewed_by = %s,
    reviewed_at = NOW()
WHERE application_id = %s
  AND status = 'PENDING'
RETURNING application_id, user_id;
"""
