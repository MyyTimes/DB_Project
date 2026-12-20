"""Raw SQL for sessions and session_meetings (owner: Muhammed Yusuf Yıldız).

Times are stored in UTC; "... AT TIME ZONE 'Europe/Istanbul'" converts them for display.
"""

# ---------- Read ----------

# One row per session with its first/last lesson, number of lessons and state.
# Meetings are aggregated in a CTE first, so the join to sessions does not multiply rows.
LIST_SESSIONS = """
    WITH meeting_span AS (
        SELECT session_id,
               COUNT(*)        AS meeting_count,
               MIN(start_time) AS first_start,
               MAX(end_time)   AS last_end
        FROM session_meetings
        GROUP BY session_id
    )
    SELECT s.session_id, s.group_name, s.capacity, s.remaining_capacity,
           w.workshop_id, w.title AS workshop_title,
           l.venue_name, l.city,
           COALESCE(ms.meeting_count, 0)                  AS meeting_count,
           ms.first_start AT TIME ZONE 'Europe/Istanbul'  AS first_local,
           ms.last_end    AT TIME ZONE 'Europe/Istanbul'  AS last_local,
           CASE WHEN ms.last_end    <  NOW() THEN 'FINISHED'
                WHEN ms.first_start <= NOW() THEN 'IN PROGRESS'
                ELSE 'UPCOMING' END                       AS state
    FROM sessions s
    JOIN workshops w ON w.workshop_id = s.workshop_id
    JOIN locations l ON l.location_id = s.location_id
    LEFT JOIN meeting_span ms ON ms.session_id = s.session_id
    WHERE NOT w.is_deleted                       -- groups of archived workshops are not offered
      AND (%(when)s = 'all'
           OR (%(when)s = 'upcoming' AND ms.last_end >= NOW())
           OR (%(when)s = 'past'     AND ms.last_end <  NOW()))
      AND (%(city)s::text IS NULL OR l.city = %(city)s)
    ORDER BY ms.first_start NULLS LAST, s.session_id
    LIMIT %(limit)s OFFSET %(offset)s
"""

# Q-11 · Seat check for upcoming groups (db/queries/q11_seat_check.sql).
# LATERAL joins recount every group's seats from bookings and the waitlist, so the stored
# remaining_capacity can be compared with the counted value; drift must be 0.
# Seat rule (M2 §8): capacity - active bookings - NOTIFIED waitlist entries (seat held for them).
SEAT_CHECK = """
    SELECT s.session_id, w.title, s.group_name, l.city,
           nm.first_start AT TIME ZONE 'Europe/Istanbul'          AS first_local,
           s.capacity,
           bk.active                                              AS active_bookings,
           wl.notified                                            AS held_for_waitlist,
           s.remaining_capacity                                   AS stored_left,
           s.capacity - bk.active - wl.notified                   AS counted_left,
           s.remaining_capacity - (s.capacity - bk.active - wl.notified) AS drift,
           wl.waiting,
           CASE WHEN s.remaining_capacity = 0 AND wl.waiting > 0 THEN 'FULL, WAITLIST'
                WHEN s.remaining_capacity = 0                    THEN 'FULL'
                WHEN s.remaining_capacity * 5 <= s.capacity      THEN 'LAST SEATS'
                ELSE 'OPEN' END                                   AS seat_state
    FROM sessions s
    JOIN workshops w ON w.workshop_id = s.workshop_id
    JOIN locations l ON l.location_id = s.location_id
    CROSS JOIN LATERAL (
        SELECT COUNT(*) AS active
        FROM bookings b
        WHERE b.session_id = s.session_id AND b.status IN ('PENDING', 'CONFIRMED')
    ) bk
    CROSS JOIN LATERAL (
        SELECT COUNT(*) FILTER (WHERE e.status = 'WAITING')  AS waiting,
               COUNT(*) FILTER (WHERE e.status = 'NOTIFIED') AS notified
        FROM waitlist_entries e
        WHERE e.session_id = s.session_id
    ) wl
    JOIN LATERAL (
        SELECT MIN(m.start_time) AS first_start
        FROM session_meetings m
        WHERE m.session_id = s.session_id
    ) nm ON nm.first_start > NOW()
    WHERE NOT w.is_deleted
      AND (%(city)s::text IS NULL OR l.city = %(city)s)
      AND (%(only_drift)s IS NOT TRUE
           OR s.remaining_capacity <> s.capacity - bk.active - wl.notified)
    ORDER BY ABS(s.remaining_capacity - (s.capacity - bk.active - wl.notified)) DESC,
             s.remaining_capacity, nm.first_start
    LIMIT %(limit)s OFFSET %(offset)s
"""

GET_SESSION = """
    SELECT s.session_id, s.group_name, s.capacity, s.remaining_capacity,
           s.workshop_id, s.location_id,
           w.title AS workshop_title, w.duration_minutes, w.price, w.is_deleted AS workshop_deleted,
           w.instructor_id, u.full_name AS instructor_name,
           l.venue_name, l.city, l.district, l.address
    FROM sessions s
    JOIN workshops w ON w.workshop_id = s.workshop_id
    JOIN users u     ON u.user_id     = w.instructor_id
    JOIN locations l ON l.location_id = s.location_id
    WHERE s.session_id = %s
"""

LIST_MEETINGS = """
    SELECT meeting_id,
           start_time AT TIME ZONE 'Europe/Istanbul' AS start_local,
           end_time   AT TIME ZONE 'Europe/Istanbul' AS end_local,
           end_time < NOW()                          AS is_past,
           start_time <= NOW()                       AS has_started
    FROM session_meetings
    WHERE session_id = %s
    ORDER BY start_time
"""

# Choices for the create / edit forms
LIST_WORKSHOP_CHOICES = """
    SELECT w.workshop_id, w.title, w.duration_minutes, u.full_name AS instructor_name
    FROM workshops w
    JOIN users u ON u.user_id = w.instructor_id
    WHERE w.is_deleted = FALSE
      AND (%(is_admin)s OR w.instructor_id = %(user_id)s)   -- instructors see only their own
    ORDER BY w.title
"""

LIST_LOCATION_CHOICES = """
    SELECT location_id, venue_name, city, district, address
    FROM locations
    ORDER BY city, venue_name, address
"""

LIST_CITIES = "SELECT DISTINCT city FROM locations ORDER BY city"

# ---------- Create (all inside one transaction, see routes.create_session) ----------

GET_WORKSHOP_FOR_SCHEDULING = """
    SELECT workshop_id, instructor_id, duration_minutes
    FROM workshops
    WHERE workshop_id = %(workshop_id)s AND is_deleted = FALSE
      AND (%(is_admin)s OR instructor_id = %(user_id)s)    -- only the owner (or an admin) schedules
"""

# Serialises scheduling per instructor: two requests for the same instructor cannot
# both pass the overlap check and then insert overlapping lessons.
LOCK_INSTRUCTOR = "SELECT user_id FROM instructors WHERE user_id = %s FOR UPDATE"

# First existing lesson of this instructor that overlaps any of the new lessons.
# Two intervals overlap when each one starts before the other ends.
FIND_OVERLAP = """
    SELECT w.title, s.group_name,
           m.start_time AT TIME ZONE 'Europe/Istanbul' AS start_local
    FROM session_meetings m
    JOIN sessions s  ON s.session_id  = m.session_id
    JOIN workshops w ON w.workshop_id = s.workshop_id
    JOIN unnest(%(starts)s::timestamptz[], %(ends)s::timestamptz[]) AS new_m(start_time, end_time)
      ON m.start_time < new_m.end_time AND new_m.start_time < m.end_time
    WHERE w.instructor_id = %(instructor_id)s
      AND m.meeting_id IS DISTINCT FROM %(exclude_id)s::int  -- a moved lesson does not clash with itself
    ORDER BY m.start_time
    LIMIT 1
"""

INSERT_SESSION = """
    INSERT INTO sessions (workshop_id, location_id, group_name, capacity, remaining_capacity)
    VALUES (%(workshop_id)s, %(location_id)s, %(group_name)s, %(capacity)s, %(capacity)s)
    RETURNING session_id
"""

# All lessons in one statement: unnest turns the two arrays into rows.
INSERT_MEETINGS = """
    INSERT INTO session_meetings (session_id, start_time, end_time)
    SELECT %(session_id)s, new_m.start_time, new_m.end_time
    FROM unnest(%(starts)s::timestamptz[], %(ends)s::timestamptz[]) AS new_m(start_time, end_time)
"""

# ---------- Update ----------

# The right-hand sides see the OLD row, so remaining_capacity moves by the change in capacity.
# If more seats are taken than the new capacity, ck_sessions_remaining rejects the update.
UPDATE_SESSION = """
    UPDATE sessions
    SET group_name         = %(group_name)s,
        location_id        = %(location_id)s,
        remaining_capacity = remaining_capacity + (%(capacity)s - capacity),
        capacity           = %(capacity)s
    WHERE session_id = %(session_id)s
"""

# ---------- One lesson (session_meetings) ----------

# Locks the session row, so two requests cannot both delete "the last but one" lesson.
LOCK_SESSION = """
    SELECT s.session_id, w.instructor_id, w.duration_minutes
    FROM sessions s
    JOIN workshops w ON w.workshop_id = s.workshop_id
    WHERE s.session_id = %s
    FOR UPDATE OF s
"""

# The meeting must belong to this session (the URL could name any meeting_id).
GET_MEETING = """
    SELECT meeting_id, session_id,
           start_time AT TIME ZONE 'Europe/Istanbul' AS start_local,
           end_time   < NOW()                        AS is_past,
           start_time <= NOW()                       AS has_started
    FROM session_meetings
    WHERE meeting_id = %(meeting_id)s AND session_id = %(session_id)s
"""

COUNT_MEETINGS = "SELECT COUNT(*) AS n FROM session_meetings WHERE session_id = %s"

INSERT_MEETING = """
    INSERT INTO session_meetings (session_id, start_time, end_time)
    VALUES (%(session_id)s, %(start)s, %(end)s)
    RETURNING meeting_id
"""

# Only lessons that have not started can be moved (attendance is only taken for past lessons).
UPDATE_MEETING = """
    UPDATE session_meetings
    SET start_time = %(start)s,
        end_time   = %(end)s
    WHERE meeting_id = %(meeting_id)s AND session_id = %(session_id)s
      AND start_time > NOW()
"""

# meeting_attendance rows would go with it (ON DELETE CASCADE), but a lesson that has not
# started has none; the start_time condition keeps past lessons and their attendance safe.
DELETE_MEETING = """
    DELETE FROM session_meetings
    WHERE meeting_id = %(meeting_id)s AND session_id = %(session_id)s
      AND start_time > NOW()
"""

# ---------- Delete ----------

# session_meetings and waitlist_entries go with it (ON DELETE CASCADE);
# bookings are ON DELETE RESTRICT, so a session that has bookings cannot be deleted.
DELETE_SESSION = "DELETE FROM sessions WHERE session_id = %s"


# ---------- Archive (NFR-08, read-only for the app) ----------
# archive_old_sessions() is run by the owner role (scripts/archive_sessions.py); the app role
# may only SELECT the *_archive tables (db/init/40_grants.sql).

ARCHIVE_TOTALS = """
    SELECT (SELECT COUNT(*) FROM sessions_archive)           AS sessions,
           (SELECT COUNT(*) FROM session_meetings_archive)   AS meetings,
           (SELECT COUNT(*) FROM bookings_archive)           AS bookings,
           (SELECT COUNT(*) FROM payments_archive)           AS payments,
           (SELECT COUNT(*) FROM reviews_archive)            AS reviews,
           (SELECT COUNT(*) FROM certificates_archive)       AS certificates,
           (SELECT COUNT(*) FROM meeting_attendance_archive) AS attendance,
           (SELECT MAX(archived_at) FROM sessions_archive) AT TIME ZONE 'Europe/Istanbul' AS last_run_local
"""

# Archived groups with their frozen lesson span and booking count. Workshops and locations are
# never archived (workshops are soft-deleted), so they can still be joined for the names.
LIST_ARCHIVED_SESSIONS = """
    WITH span AS (
        SELECT session_id, COUNT(*) AS meeting_count, MAX(end_time) AS last_end
        FROM session_meetings_archive
        GROUP BY session_id
    ), bk AS (
        SELECT session_id, COUNT(*) AS bookings,
               COUNT(*) FILTER (WHERE status = 'CONFIRMED') AS confirmed
        FROM bookings_archive
        GROUP BY session_id
    )
    SELECT sa.session_id, sa.group_name, sa.capacity,
           w.title AS workshop_title, l.city,
           COALESCE(span.meeting_count, 0) AS meeting_count,
           span.last_end AT TIME ZONE 'Europe/Istanbul' AS last_local,
           COALESCE(bk.bookings, 0)  AS bookings,
           COALESCE(bk.confirmed, 0) AS confirmed,
           sa.archived_at AT TIME ZONE 'Europe/Istanbul' AS archived_local
    FROM sessions_archive sa
    LEFT JOIN workshops w ON w.workshop_id = sa.workshop_id
    LEFT JOIN locations l ON l.location_id = sa.location_id
    LEFT JOIN span ON span.session_id = sa.session_id
    LEFT JOIN bk   ON bk.session_id   = sa.session_id
    ORDER BY sa.archived_at DESC, span.last_end DESC
    LIMIT %(limit)s OFFSET %(offset)s
"""

# What the next run would move: the same selection as the procedure (last lesson ended
# before NOW() - cut-off), counted on the live tables.
ARCHIVE_PREVIEW = """
    WITH old_s AS (
        SELECT session_id
        FROM session_meetings
        GROUP BY session_id
        HAVING MAX(end_time) < NOW() - %(older_than)s::interval
    )
    SELECT (SELECT COUNT(*) FROM old_s) AS sessions,
           (SELECT COUNT(*) FROM bookings b WHERE b.session_id IN (SELECT session_id FROM old_s)) AS bookings,
           (SELECT COUNT(*) FROM sessions) AS live_sessions
"""
