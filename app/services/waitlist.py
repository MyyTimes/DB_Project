from app.database import query, transaction

NOTIFY_NEXT = """
    UPDATE waitlist_entries
    SET status = 'NOTIFIED', notified_at = NOW()
    WHERE waitlist_id = (
        SELECT e.waitlist_id
        FROM waitlist_entries e
        JOIN users u ON u.user_id = e.user_id
        WHERE e.session_id = %s AND e.status = 'WAITING'
          AND NOT u.is_banned AND NOT u.is_deleted
          AND (SELECT MIN(m.start_time) FROM session_meetings m
               WHERE m.session_id = e.session_id) > NOW()
        ORDER BY e.joined_at, e.waitlist_id
        LIMIT 1
        FOR UPDATE OF e SKIP LOCKED
    )
    RETURNING waitlist_id, user_id, notified_at
"""

SESSIONS_WITH_EXPIRED_HOLDS = """
    SELECT DISTINCT session_id
    FROM waitlist_entries
    WHERE status = 'NOTIFIED'
      AND notified_at < NOW() - INTERVAL '24 hours'
    ORDER BY session_id
"""

LOCK_SESSION = "SELECT 1 FROM sessions WHERE session_id = %s FOR UPDATE"

EXPIRE_HOLDS = """
    UPDATE waitlist_entries
    SET status = 'EXPIRED'
    WHERE session_id = %s
      AND status = 'NOTIFIED'
      AND notified_at < NOW() - INTERVAL '24 hours'
    RETURNING waitlist_id
"""

FREE_SEAT = """
    UPDATE sessions
    SET remaining_capacity = remaining_capacity + 1
    WHERE session_id = %s
"""


def on_seat_freed(cur, session_id):
    cur.execute(NOTIFY_NEXT, (session_id,))
    return cur.fetchone()


def release_expired_holds():
    for row in query(SESSIONS_WITH_EXPIRED_HOLDS):
        session_id = row["session_id"]
        with transaction() as cur:
            cur.execute(LOCK_SESSION, (session_id,))
            cur.execute(EXPIRE_HOLDS, (session_id,))
            for _ in cur.fetchall():
                if on_seat_freed(cur, session_id) is None:
                    cur.execute(FREE_SEAT, (session_id,))