"""Audit log helper for recording booking and payment status changes (NFR-10)."""


def log_status_change(cur, table, record_id, old, new, actor_id, changed_at=None):
    """Insert an immutable audit log row within the caller's transaction."""
    if changed_at is None:
        cur.execute(
            """
            INSERT INTO audit_logs (actor_user_id, table_name, record_id, old_status, new_status)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (actor_id, table, record_id, old, new),
        )
    else:
        cur.execute(
            """
            INSERT INTO audit_logs (actor_user_id, table_name, record_id, old_status, new_status, changed_at)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (actor_id, table, record_id, old, new, changed_at),
        )