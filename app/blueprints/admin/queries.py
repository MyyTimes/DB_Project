"""Raw SQL queries for the admin blueprint (FR-16, Q-05, Q-10)."""

LIST_USERS = """
SELECT u.user_id, u.full_name, u.email, u.phone_number, u.role, u.is_banned, u.is_deleted, u.created_at
FROM users u
WHERE (%(role)s::text IS NULL OR u.role = %(role)s)
  AND (%(show_deleted)s = TRUE OR u.is_deleted = FALSE)
  AND (%(q)s::text IS NULL
       OR u.full_name ILIKE '%%' || %(q)s || '%%'
       OR u.email ILIKE '%%' || %(q)s || '%%')
ORDER BY u.user_id
LIMIT %(limit)s OFFSET %(offset)s;
"""

COUNT_USERS = """
SELECT COUNT(*) AS total
FROM users u
WHERE (%(role)s::text IS NULL OR u.role = %(role)s)
  AND (%(show_deleted)s = TRUE OR u.is_deleted = FALSE)
  AND (%(q)s::text IS NULL
       OR u.full_name ILIKE '%%' || %(q)s || '%%'
       OR u.email ILIKE '%%' || %(q)s || '%%');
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
    ia.submitted_at AT TIME ZONE 'Europe/Istanbul' AS submitted_at,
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

LIST_MAIN_CATEGORIES = """
SELECT category_id, name
FROM categories
WHERE parent_id IS NULL
  AND is_deleted = FALSE
ORDER BY name;
"""

CATEGORY_COMPLETERS_Q10 = """
SELECT
    mc.category_id  AS main_category_id,
    mc.name         AS main_category,
    u.user_id,
    u.full_name,
    u.email,
    (
        SELECT COUNT(*)
        FROM categories sub_cnt
        WHERE sub_cnt.parent_id = mc.category_id
          AND sub_cnt.is_deleted = FALSE
    ) AS total_subcategories,
    (
        SELECT COUNT(DISTINCT b.booking_id)
        FROM bookings b
        JOIN sessions s   ON s.session_id = b.session_id
        JOIN workshops w  ON w.workshop_id = s.workshop_id
        JOIN categories c ON c.category_id = w.category_id
        WHERE b.user_id = u.user_id
          AND b.status = 'CONFIRMED'
          AND b.is_attended = TRUE
          AND c.parent_id = mc.category_id
          AND c.is_deleted = FALSE
    ) AS attended_bookings_in_category
FROM users u
CROSS JOIN categories mc
WHERE u.is_deleted = FALSE
  AND u.is_banned = FALSE
  AND mc.parent_id IS NULL
  AND mc.is_deleted = FALSE
  AND (%(main_category_id)s::int IS NULL OR mc.category_id = %(main_category_id)s)
  AND EXISTS (
      SELECT 1
      FROM categories sub_any
      WHERE sub_any.parent_id = mc.category_id
        AND sub_any.is_deleted = FALSE
  )
  AND NOT EXISTS (
      SELECT 1
      FROM categories sub
      WHERE sub.parent_id = mc.category_id
        AND sub.is_deleted = FALSE
        AND NOT EXISTS (
            SELECT 1
            FROM bookings b
            JOIN sessions s  ON s.session_id = b.session_id
            JOIN workshops w ON w.workshop_id = s.workshop_id
            WHERE b.user_id = u.user_id
              AND b.status = 'CONFIRMED'
              AND b.is_attended = TRUE
              AND w.category_id = sub.category_id
        )
  )
ORDER BY mc.name, attended_bookings_in_category DESC, u.user_id;
"""

LIST_AUDIT_LOGS = """
SELECT
    al.log_id,
    al.table_name,
    al.record_id,
    al.old_status,
    al.new_status,
    al.changed_at AT TIME ZONE 'Europe/Istanbul' AS changed_at,
    al.actor_user_id,
    u.full_name AS actor_name,
    u.email     AS actor_email
FROM audit_logs al
LEFT JOIN users u ON u.user_id = al.actor_user_id
WHERE (%(table_name)s::text IS NULL OR al.table_name = %(table_name)s)
  AND (%(new_status)s::text IS NULL OR al.new_status = %(new_status)s)
  AND (%(record_id)s::int IS NULL OR al.record_id = %(record_id)s)
ORDER BY al.changed_at DESC, al.log_id DESC
LIMIT %(limit)s OFFSET %(offset)s;
"""

COUNT_AUDIT_LOGS = """
SELECT COUNT(*) AS total
FROM audit_logs al
WHERE (%(table_name)s::text IS NULL OR al.table_name = %(table_name)s)
  AND (%(new_status)s::text IS NULL OR al.new_status = %(new_status)s)
  AND (%(record_id)s::int IS NULL OR al.record_id = %(record_id)s);
"""
