"""Raw SQL used by the main blueprint."""

HEALTH_CHECK = """
    SELECT current_database()          AS database,
           current_user                AS db_user,
           current_setting('TimeZone') AS timezone,
           NOW()                       AS db_time,
           version()                   AS version
"""

LIST_TABLES = """
    SELECT table_name
    FROM information_schema.tables
    WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
    ORDER BY table_name
"""
FEATURED_WORKSHOPS = """
    SELECT w.workshop_id, w.title, c.name AS category,
           u.full_name AS instructor_name, w.price, w.duration_minutes,
           wm.media_url AS cover_url
    FROM workshops w
    JOIN categories c ON c.category_id = w.category_id
    JOIN users u      ON u.user_id = w.instructor_id
    LEFT JOIN workshop_media wm
           ON wm.workshop_id = w.workshop_id AND wm.is_thumbnail
    WHERE NOT w.is_deleted
    ORDER BY (
        SELECT MIN(sm.start_time)
        FROM sessions s
        JOIN session_meetings sm ON sm.session_id = s.session_id
        WHERE s.workshop_id = w.workshop_id
          AND sm.start_time > NOW()
    ) ASC NULLS LAST, w.workshop_id ASC
    LIMIT 3
"""

RECENT_REVIEWS = """
    SELECT r.review_id, r.rating, r.comment,
           CASE WHEN r.is_anonymous THEN 'Anonymous' ELSE u.full_name END AS reviewer_name,
           r.created_at AT TIME ZONE 'Europe/Istanbul' AS created_local,
           w.workshop_id, w.title AS workshop_title
    FROM reviews r
    JOIN bookings b  ON b.booking_id = r.booking_id
    JOIN users u     ON u.user_id = b.user_id
    JOIN sessions s  ON s.session_id = b.session_id
    JOIN workshops w ON w.workshop_id = s.workshop_id
    WHERE NOT w.is_deleted
      AND r.comment IS NOT NULL
      AND LENGTH(TRIM(r.comment)) > 0
    ORDER BY r.rating DESC, r.created_at DESC
    LIMIT 3
"""