"""scripts/archive_sessions.py: run the NFR-08 archive job as the owner role.

Moves every session whose last lesson ended more than --older-than ago, with all its rows,
into the *_archive tables (procedure archive_old_sessions in db/init/18_archive.sql).

Usage:
    python scripts/archive_sessions.py                         # default cut-off: 2 years
    python scripts/archive_sessions.py --older-than "6 months"
    python scripts/archive_sessions.py --older-than "6 months" --dry-run   # count, then roll back
"""
import argparse
import os
import pathlib

import psycopg2
from dotenv import load_dotenv

ROOT = pathlib.Path(__file__).resolve().parents[1]

COUNTS = """
    SELECT (SELECT COUNT(*) FROM sessions)         AS sessions,
           (SELECT COUNT(*) FROM bookings)         AS bookings,
           (SELECT COUNT(*) FROM sessions_archive) AS archived_sessions,
           (SELECT COUNT(*) FROM bookings_archive) AS archived_bookings
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--older-than", default="2 years", help='PostgreSQL interval, e.g. "6 months"')
    ap.add_argument("--dry-run", action="store_true", help="show what would move, then roll back")
    args = ap.parse_args()

    load_dotenv(ROOT / ".env")
    db_url = os.environ.get("OWNER_DATABASE_URL") or \
        "postgresql://fabersql_owner:owner_dev_password@localhost:5432/fabersql"

    conn = psycopg2.connect(db_url)
    try:
        with conn.cursor() as cur:
            cur.execute(COUNTS)
            before = cur.fetchone()
            cur.execute("CALL archive_old_sessions(%s::interval)", (args.older_than,))
            cur.execute(COUNTS)
            after = cur.fetchone()
        for notice in conn.notices:
            print(notice.strip())
        print(f"live sessions  {before[0]:>6} -> {after[0]:>6}   archived {before[2]:>6} -> {after[2]:>6}")
        print(f"live bookings  {before[1]:>6} -> {after[1]:>6}   archived {before[3]:>6} -> {after[3]:>6}")
        if args.dry_run:
            conn.rollback()
            print("Dry run: rolled back, nothing was moved.")
        else:
            conn.commit()
            print("Committed.")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
