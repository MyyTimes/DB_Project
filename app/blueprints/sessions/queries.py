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
    WHERE (%(when)s = 'all'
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
           w.title AS workshop_title, w.duration_minutes, w.price,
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
           end_time < NOW()                          AS is_past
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
    SELECT location_id, venue_name, city, district
    FROM locations
    ORDER BY city, venue_name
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

# ---------- Delete ----------

# session_meetings and waitlist_entries go with it (ON DELETE CASCADE);
# bookings are ON DELETE RESTRICT, so a session that has bookings cannot be deleted.
DELETE_SESSION = "DELETE FROM sessions WHERE session_id = %s"
