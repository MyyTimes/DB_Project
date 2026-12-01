"""Python <-> PostgreSQL connection layer (psycopg2, raw SQL, no ORM).

Every blueprint talks to the database only through these three helpers:

    query(sql, params, one=False)   SELECT ... -> list of dict rows (or one row / None)
    execute(sql, params)            single INSERT / UPDATE / DELETE, committed at once;
                                    returns the RETURNING row if the statement has one
    with transaction() as cur:      several statements that must succeed or fail together;
        cur.execute(...)            COMMIT at the end of the block, ROLLBACK on any exception

Always pass values as params with %s placeholders, never with f-strings or "+":
    query("SELECT * FROM locations WHERE city = %s", (city,))

One connection is borrowed from the pool per request and returned automatically
when the request ends (see close_connection).
"""
import threading
from contextlib import contextmanager

from flask import current_app, g
from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool

_pool = None
_pool_lock = threading.Lock()


def init_app(app):
    """Register the per-request connection cleanup. The pool itself is created lazily,
    so the app can start (and show a proper error page) even if the database is down."""
    app.teardown_appcontext(close_connection)


def _get_pool():
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                cfg = current_app.config
                _pool = ThreadedConnectionPool(
                    cfg["DB_POOL_MIN"],
                    cfg["DB_POOL_MAX"],
                    host=cfg["DB_HOST"],
                    port=cfg["DB_PORT"],
                    dbname=cfg["DB_NAME"],
                    user=cfg["DB_USER"],
                    password=cfg["DB_PASSWORD"],
                    cursor_factory=RealDictCursor,  # rows come back as dicts: row["city"]
                    options="-c timezone=UTC",
                    connect_timeout=5,
                )
    return _pool


def get_connection():
    """The connection of the current request (borrowed from the pool on first use)."""
    if "db_conn" not in g:
        g.db_conn = _get_pool().getconn()
    return g.db_conn


def close_connection(exc=None):
    """Return the request's connection to the pool; roll back anything left uncommitted."""
    conn = g.pop("db_conn", None)
    if conn is None:
        return
    broken = bool(conn.closed)
    if not broken:
        try:
            conn.rollback()
        except Exception:
            broken = True
    _get_pool().putconn(conn, close=broken)


def _ensure_not_in_transaction():
    if g.get("db_in_transaction"):
        raise RuntimeError(
            "query()/execute() was called inside `with transaction()`. "
            "Use the cursor of the transaction block instead, otherwise it would commit half of the work."
        )


def query(sql, params=None, one=False):
    """Run a SELECT and return its rows as dicts (or the first row / None with one=True)."""
    _ensure_not_in_transaction()
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            rows = cur.fetchall()
        conn.commit()  # end the implicit read transaction
    except Exception:
        conn.rollback()
        raise
    if one:
        return rows[0] if rows else None
    return rows


def execute(sql, params=None):
    """Run one INSERT / UPDATE / DELETE and commit it.

    Returns the first RETURNING row if the statement has a RETURNING clause,
    otherwise the number of affected rows.
    """
    _ensure_not_in_transaction()
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            result = cur.fetchone() if cur.description else cur.rowcount
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    return result


@contextmanager
def transaction():
    """Run several statements atomically.

        with transaction() as cur:
            cur.execute("SELECT ... FROM sessions WHERE session_id = %s FOR UPDATE", (sid,))
            cur.execute("UPDATE sessions SET remaining_capacity = remaining_capacity - 1 ...")
            cur.execute("INSERT INTO bookings (...) VALUES (%s, %s) RETURNING booking_id", (...))
            booking = cur.fetchone()

    COMMIT when the block ends normally, ROLLBACK if anything inside raises.
    """
    _ensure_not_in_transaction()
    conn = get_connection()
    g.db_in_transaction = True
    try:
        with conn.cursor() as cur:
            yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        g.db_in_transaction = False
