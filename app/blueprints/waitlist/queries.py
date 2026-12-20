JOIN_WAITLIST = """
    INSERT INTO waitlist_entries (user_id, session_id)
    SELECT %(user_id)s, s.session_id
    FROM sessions s
    WHERE s.session_id = %(session_id)s
      AND s.remaining_capacity = 0
      AND (SELECT MIN(m.start_time) FROM session_meetings m
           WHERE m.session_id = s.session_id) > NOW()
      AND NOT EXISTS (
          SELECT 1 FROM bookings b
          WHERE b.session_id = s.session_id
            AND b.user_id = %(user_id)s
            AND b.status <> 'CANCELLED'
      )
    RETURNING waitlist_id
"""

MY_WAITLIST = """
    WITH queue AS (
        SELECT w.waitlist_id,
               ROW_NUMBER() OVER (PARTITION BY w.session_id ORDER BY w.joined_at, w.waitlist_id) AS position,
               COUNT(*) OVER (PARTITION BY w.session_id) AS queue_length
        FROM waitlist_entries w
        JOIN users u ON u.user_id = w.user_id
        WHERE w.status = 'WAITING' AND NOT u.is_banned AND NOT u.is_deleted
    )
    SELECT e.waitlist_id, e.status,
           e.joined_at AT TIME ZONE 'Europe/Istanbul' AS joined_local,
           (e.notified_at + INTERVAL '24 hours') AT TIME ZONE 'Europe/Istanbul' AS held_until_local,
           e.notified_at > NOW() - INTERVAL '24 hours' AS hold_active,
           q.position, q.queue_length,
           s.session_id, s.group_name, w.workshop_id, w.title
    FROM waitlist_entries e
    JOIN sessions s  ON s.session_id = e.session_id
    JOIN workshops w ON w.workshop_id = s.workshop_id
    LEFT JOIN queue q ON q.waitlist_id = e.waitlist_id
    WHERE e.user_id = %s
    ORDER BY CASE e.status WHEN 'NOTIFIED' THEN 0 WHEN 'WAITING' THEN 1 ELSE 2 END,
             e.joined_at DESC
"""

LEAVE_WAITLIST = """
    DELETE FROM waitlist_entries
    WHERE waitlist_id = %s AND user_id = %s
    RETURNING session_id, status
"""

RELEASE_SEAT = """
    UPDATE sessions
    SET remaining_capacity = remaining_capacity + 1
    WHERE session_id = %s
"""

HELD_SEAT_COUNT = """
    SELECT COUNT(*) AS held
    FROM waitlist_entries
    WHERE user_id = %s
      AND status = 'NOTIFIED'
      AND notified_at > NOW() - INTERVAL '24 hours'
"""