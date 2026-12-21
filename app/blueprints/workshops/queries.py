"""Raw SQL for workshops, workshop_media, detail view, and CRUD (owner: Eren Oğuz)."""

WORKSHOP_SORT_SQL = {
    "upcoming": "next_session_at ASC NULLS LAST, w.workshop_id ASC",
    "newest": "w.created_at DESC, w.workshop_id DESC",
    "rating": "rev.avg_rating DESC NULLS LAST, rev.review_count DESC NULLS LAST, w.workshop_id ASC",
    "price_asc": "w.price ASC, w.workshop_id ASC",
    "price_desc": "w.price DESC, w.workshop_id ASC",
}

LIST_WORKSHOPS_TEMPLATE = """
    SELECT w.workshop_id, w.title, c.name AS category, u.full_name AS instructor_name,
           w.instructor_id, w.price, w.duration_minutes, wm.media_url AS cover_url,
           COALESCE(rev.avg_rating, 0) AS avg_rating,
           COALESCE(rev.review_count, 0) AS review_count,
           (
               SELECT MIN(sm.start_time) AT TIME ZONE 'Europe/Istanbul'
               FROM sessions s
               JOIN session_meetings sm ON sm.session_id = s.session_id
               WHERE s.workshop_id = w.workshop_id
                 AND sm.start_time > NOW()
           ) AS next_session_at,
           COUNT(*) OVER() AS total_count
    FROM workshops w
    JOIN categories c ON c.category_id = w.category_id
    JOIN users u      ON u.user_id = w.instructor_id
    LEFT JOIN workshop_media wm
           ON wm.workshop_id = w.workshop_id AND wm.is_thumbnail
    LEFT JOIN (
        SELECT s.workshop_id,
               ROUND(AVG(r.rating)::numeric, 1) AS avg_rating,
               COUNT(r.review_id) AS review_count
        FROM reviews r
        JOIN bookings b ON b.booking_id = r.booking_id
        JOIN sessions s ON s.session_id = b.session_id
        GROUP BY s.workshop_id
    ) rev ON rev.workshop_id = w.workshop_id
    WHERE NOT w.is_deleted
      AND NOT c.is_deleted
      AND (%(category_id)s IS NULL OR w.category_id = %(category_id)s)
    ORDER BY {order_by}
    LIMIT %(limit)s OFFSET %(offset)s
"""

LIST_CATEGORIES = """
    SELECT category_id, name
    FROM categories
    WHERE parent_id IS NOT NULL AND NOT is_deleted
    ORDER BY name
"""

# Instructors an admin can create a workshop for: active INSTRUCTOR accounts with an instructor profile.
LIST_ACTIVE_INSTRUCTORS = """
    SELECT i.user_id, u.full_name
    FROM instructors i
    JOIN users u ON u.user_id = i.user_id
    WHERE u.role = 'INSTRUCTOR' AND NOT u.is_banned AND NOT u.is_deleted
    ORDER BY u.full_name, i.user_id
"""

GET_WORKSHOP_DETAIL = """
    SELECT w.workshop_id, w.instructor_id, w.category_id,
           w.title, w.description, w.price, w.duration_minutes, w.created_at,
           c.name AS category_name,
           u.full_name AS instructor_name,
           i.bio AS instructor_bio
    FROM workshops w
    JOIN categories c  ON c.category_id = w.category_id
    JOIN users u       ON u.user_id = w.instructor_id
    LEFT JOIN instructors i ON i.user_id = w.instructor_id
    WHERE w.workshop_id = %s AND NOT w.is_deleted
"""

GET_WORKSHOP_FOR_EDIT = """
    SELECT workshop_id, instructor_id, category_id, title, description, price, duration_minutes
    FROM workshops
    WHERE workshop_id = %s AND NOT is_deleted
"""

LIST_WORKSHOP_MEDIA = """
    SELECT media_url, media_type, is_thumbnail
    FROM workshop_media
    WHERE workshop_id = %s
    ORDER BY is_thumbnail DESC, media_url
"""

LIST_WORKSHOP_SESSIONS = """
    SELECT s.session_id, s.capacity, s.remaining_capacity,
           l.venue_name, l.city, l.district,
           MIN(sm.start_time) AS first_meeting_at
    FROM sessions s
    JOIN locations l ON l.location_id = s.location_id
    LEFT JOIN session_meetings sm ON sm.session_id = s.session_id
    WHERE s.workshop_id = %s
    GROUP BY s.session_id, s.capacity, s.remaining_capacity,
             l.venue_name, l.city, l.district
    HAVING MIN(sm.start_time) > NOW()
    ORDER BY first_meeting_at ASC, s.session_id
"""

LIST_WORKSHOP_REVIEWS = """
    SELECT r.review_id, r.rating, r.comment, r.created_at,
           CASE WHEN r.is_anonymous THEN 'Anonymous' ELSE u.full_name END AS student_name
    FROM reviews r
    JOIN bookings b ON b.booking_id = r.booking_id
    JOIN sessions s ON s.session_id = b.session_id
    JOIN users u    ON u.user_id = b.user_id
    WHERE s.workshop_id = %s
    ORDER BY r.created_at DESC
"""

INSERT_WORKSHOP = """
    INSERT INTO workshops (instructor_id, category_id, title, description, price, duration_minutes)
    VALUES (%(instructor_id)s, %(category_id)s, %(title)s, %(description)s,
            %(price)s, %(duration_minutes)s)
    RETURNING workshop_id
"""

UPDATE_WORKSHOP = """
    UPDATE workshops
    SET category_id      = %(category_id)s,
        title            = %(title)s,
        description      = %(description)s,
        price            = %(price)s,
        duration_minutes = %(duration_minutes)s
    WHERE workshop_id = %(workshop_id)s AND NOT is_deleted
    RETURNING workshop_id
"""

SOFT_DELETE_WORKSHOP = """
    UPDATE workshops
    SET is_deleted = TRUE
    WHERE workshop_id = %s AND NOT is_deleted
    RETURNING workshop_id
"""

CLEAR_WORKSHOP_THUMBNAIL = """
    UPDATE workshop_media
    SET is_thumbnail = FALSE
    WHERE workshop_id = %s AND is_thumbnail = TRUE
"""

INSERT_WORKSHOP_MEDIA = """
    INSERT INTO workshop_media (workshop_id, media_url, media_type, is_thumbnail)
    VALUES (%(workshop_id)s, %(media_url)s, %(media_type)s, %(is_thumbnail)s)
"""

SET_WORKSHOP_THUMBNAIL = """
    UPDATE workshop_media
    SET is_thumbnail = (media_url = %(media_url)s)
    WHERE workshop_id = %(workshop_id)s
"""

DELETE_WORKSHOP_MEDIA = """
    DELETE FROM workshop_media
    WHERE workshop_id = %s AND media_url = %s
"""

WORKSHOP_HAS_ACTIVE_BOOKINGS = """
    SELECT EXISTS (
        SELECT 1
        FROM bookings b
        JOIN sessions s ON s.session_id = b.session_id
        WHERE s.workshop_id = %s
          AND b.status = 'CONFIRMED'
          AND (SELECT MAX(m.end_time) FROM session_meetings m
               WHERE m.session_id = s.session_id) > NOW()
    ) AS busy
"""