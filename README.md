# FaberSQL · Hobby Workshop Marketplace

BBF 302E Database Systems, Fall 2026. Flask + PostgreSQL 16, raw SQL only.

## Team

| Member | GitHub | Tables | Shared job |
|---|---|---|---|
| Eren Kadir Çevik (leader) | @erenkadircevik | bookings, payments, certificates, meeting_attendance | Repo, integration, PR review / merge, submission |
| Muhammed Yusuf Yıldız | @myytimes | instructors, locations, sessions, session_meetings, `*_archive` | Flask platform (Docker, app factory, DB pool), archiving |
| Eren Oğuz | @erenogz | workshops, workshop_media, coupons | Shared UI layout |
| Eray Sezgin Sarıdağ | @szgneray | categories, waitlist_entries, reviews | Search page, constraint tests |
| Ömer Faruk Kaya | @solomer | users, instructor_applications, audit_logs | Auth / roles, `reset_db.py` and seed pipeline |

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

The same job as a script, with before/after counts (`--dry-run` rolls it back):

```powershell
python scripts/archive_sessions.py --older-than "6 months" --dry-run
```

Admins can see what has been archived, and what the next run would move, at `/sessions/archive`.

## Project structure

```
db/init/          SQL run by Postgres on first start, in name order (one file per table, owner in the header)
scripts/          reset_db.py — rebuilds schema from db/init/ and optionally runs seed;
                  archive_sessions.py — runs the NFR-08 archive job as the owner role
seed/             seed.py (orchestrator) and per-domain seed modules (e.g. seed_users.py)
app/__init__.py   create_app(): config, blueprints, error pages
app/database.py   query() / execute() / transaction() — the only way to talk to the DB (raw SQL, %s params)
app/blueprints/   one package per feature: __init__.py (bp), routes.py, queries.py (SQL strings)
app/templates/    base.html, partials/, errors/, <blueprint>/
app/static/       css/, js/, img/, vendor/
db/queries/       Q-01 – Q-11 report queries (owner, FRs and how to run them in each header)
db/tests/         constraints.sql (rejected rows) and consistency.sql (cross-table checks, all 0)
docs/             M2_revisions.md, M3_revisions.md, evidence/,
                  FaberSQL_Relational_Schema_M2.png (earlier relational schema, before the M3 changes),
                  FaberSQL_ER_Conceptual_M3.png, FaberSQL_Relational_Schema_M3.png (M3 versions),
                  FaberSQL_ER_Conceptual_M4.png (final conceptual model, Chen / EER),
                  FaberSQL_Relational_Schema_M4.png (final relational schema as implemented in db/init)
```

Adding a new part: create `db/init/NN_<table>.sql`, create `app/blueprints/<name>/`
(copy `main/` as a template), import and register its blueprint in `_register_blueprints` in `app/__init__.py`,
put its templates in `app/templates/<name>/`, and its report queries in `db/queries/qNN_<name>.sql`.

## Work plan

| Milestone | Status |
|---|---|
| M1: requirements (FR / NFR) | Done |
| M2: ER design, relational schema, query plan | Done |
| M3: schema in PostgreSQL, constraints and tests, seed data, Flask app with raw SQL, Q-01 – Q-11 | Done (changes from M2 in `docs/M2_revisions.md`) |
| M4: remaining Flask pages, final report and demo | Done (changes from M3 in `docs/M3_revisions.md`) |

Completed in M4:

| Member | Work |
|---|---|
| Eren Kadir Çevik | Q-03 group summary page and Q-07 on the attendance page; booking / payment report for admins; retry after a rejected payment; attendance locked after a certificate; category delete guard and reusable category names |
| Muhammed Yusuf Yıldız | Adding, moving and cancelling the lessons of an existing group; Q-02 filter by date range; archive script and archive page; removing the instructor role |
| Eren Oğuz | Report pages for Q-04 and Q-08; workshop delete guard; workshop list and theme redesign |
| Eray Sezgin Sarıdağ | Notification of the next waiting user and automatic expiry of held seats; Flask page for Q-09 |
| Ömer Faruk Kaya | Audit log viewer for admins; Flask page for Q-10; password reset; withdrawing a pending instructor application |

Not implemented (planned for M4):

- Media upload: media is still added by URL.
- Automatic scheduling of the archiving job: it is started by hand with `scripts/archive_sessions.py`.

Every change goes through a pull request to `main` and is reviewed before merge.



*--Made by team FaberSQL with ❤︎ and just a little bit of stress · Fall 2026--*
