# FaberSQL · Hobby Workshop Marketplace

BBF 302E Database Systems, Fall 2026. Flask + PostgreSQL 16, raw SQL only.

## Team

| Member | GitHub | Tables | Shared job |
|---|---|---|---|
| Eren Kadir Çevik (leader) | @erenkadircevik | bookings, payments, certificates | Repo, integration, submission |
| Muhammed Yusuf Yıldız | @myytimes | instructors, locations, sessions, session_meetings | Flask platform |
| Eren Oğuz | @erenogz | workshops, workshop_media, coupons | UI and search |
| Eray Sezgin Sarıdağ | @szgneray | categories, waitlist_entries, reviews | Scheduling, constraint tests |
| Ömer Faruk Kaya | @solomer | users, instructor_applications, audit_logs | Database build and seed |

## Decisions
1. PostgreSQL 16 in Docker (container `fabersql-db`)
2. psycopg2 with a connection pool; raw SQL with %s parameters only
3. Jinja2 + Bootstrap 5
4. Login with Flask's session cookie
5. bcrypt passwords
6. Flask connects as `fabersql_app`; DDL runs as `fabersql_owner`

## Run it

Requirements: Docker Desktop, Python 3.12.

```powershell
Copy-Item .env.example .env          # then change the passwords in .env (ensure OWNER_DATABASE_URL is set)
docker compose up -d db              # PostgreSQL 16 on localhost:5432, schema from db/init
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/reset_db.py --seed --small   # rebuild schema & seed (~10% rows); omit --small for full seed
python main.py                       # http://127.0.0.1:5000  ·  DB check: /health
```

Or run Flask in Docker too: `docker compose up -d` (web on http://localhost:5000).

### Demo accounts (seeded)

All seeded accounts share the password **`Demo1234!`**:

| Role | Email | Password |
|---|---|---|
| `ADMIN` | `admin@fabersql.test` | `Demo1234!` |
| `INSTRUCTOR` | `instructor@fabersql.test` | `Demo1234!` |
| `USER` | `user@fabersql.test` | `Demo1234!` |

### Rebuild & Seed the Database

- **Fast rebuild (recommended):** `python scripts/reset_db.py --seed --small` drops and recreates the `public` schema in FK order, skips empty `.sql` files, and runs the seed pipeline (omit `--small` for the full dataset).
- **Full container reset (deletes volume):** `docker compose down -v` then `docker compose up -d db`. The files in `db/init` only run automatically when the volume is first created.

### Archiving old sessions (NFR-08)

Run by the database owner, not by the web app. Sessions whose last lesson ended more than two years ago move, with their meetings, bookings, payments, reviews, certificates and attendance, into the `*_archive` tables in one transaction.

```powershell
docker exec -it fabersql-db psql -U fabersql_owner -d fabersql -c "CALL archive_old_sessions();"
```

A shorter period can be given, e.g. `CALL archive_old_sessions(INTERVAL '1 year');`. To try it without changing data, run it between `BEGIN;` and `ROLLBACK;`.

## Project structure

```
db/init/          SQL run by Postgres on first start, in name order (one file per table, owner in the header)
scripts/          reset_db.py — rebuilds schema from db/init/ and optionally runs seed
seed/             seed.py (orchestrator) and per-domain seed modules (e.g. seed_users.py)
app/__init__.py   create_app(): config, blueprints, error pages
app/database.py   query() / execute() / transaction() — the only way to talk to the DB (raw SQL, %s params)
app/blueprints/   one package per feature: __init__.py (bp), routes.py, queries.py (SQL strings)
app/templates/    base.html, partials/, errors/, <blueprint>/
app/static/       css/, js/, img/, vendor/
```

Adding your part: create `db/init/NN_<table>.sql`, create `app/blueprints/<name>/`
(copy `main/` as a template), uncomment its line in `_register_blueprints` in `app/__init__.py`,
put its templates in `app/templates/<name>/`.

## Work plan
(will be added)



*--Made by team FaberSQL with ❤︎ and just a little bit of stress · Fall 2026--*
