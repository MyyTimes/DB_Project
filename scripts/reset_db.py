"""scripts/reset_db.py: rebuild the database from db/init/ in FK order.
Usage: python scripts/reset_db.py [--seed] [--small]"""
import argparse
import os
import pathlib
import subprocess
import sys
import psycopg2
from dotenv import load_dotenv

ROOT = pathlib.Path(__file__).resolve().parents[1]
SQL_DIR = ROOT / "db" / "init"

def run_file(cur, path):
    sql = path.read_text(encoding="utf-8-sig").strip()
    if not sql:
        print("  [BOŞ ATLANDI]", path.relative_to(ROOT))
        return
    print(" ", path.relative_to(ROOT))
    cur.execute(sql)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", action="store_true", help="fill the tables after building")
    ap.add_argument("--small", action="store_true", help="about 10% of the rows")
    args = ap.parse_args()

    load_dotenv(ROOT / ".env")
    db_url = os.environ.get("OWNER_DATABASE_URL")
    if not db_url:
        db_url = "postgresql://fabersql_owner:owner_dev_password@localhost:5432/fabersql"

    conn = psycopg2.connect(db_url)
    with conn, conn.cursor() as cur:
        print("Dropping and recreating schema public...")
        cur.execute("DROP SCHEMA IF EXISTS public CASCADE; CREATE SCHEMA public;")

        for f in sorted(SQL_DIR.glob("*.sql")):
            run_file(cur, f)

    conn.close()
    print("Schema built.")

    if args.seed:
        cmd = [sys.executable, "-m", "seed.seed"] + (["--small"] if args.small else [])
        subprocess.run(cmd, cwd=ROOT, check=True)

if __name__ == "__main__":
    main()
