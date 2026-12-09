NOTIFY_NEXT = """
    UPDATE waitlist_entries
    SET status = 'NOTIFIED', notified_at = NOW()
    WHERE waitlist_id = (
        SELECT waitlist_id
        FROM waitlist_entries
        WHERE session_id = %s AND status = 'WAITING'
        ORDER BY joined_at, waitlist_id
        LIMIT 1
        FOR UPDATE SKIP LOCKED
    )
    RETURNING waitlist_id, user_id, notified_at
"""


def on_seat_freed(cur, session_id):
    cur.execute(NOTIFY_NEXT, (session_id,))
    return cur.fetchone()