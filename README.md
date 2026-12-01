# FaberSQL · Hobby Workshop Marketplace

BBF 302E Database Systems, Fall 2026. Flask + PostgreSQL 16, raw SQL only.

## Team

| Member | GitHub | Tables | Shared job |
|---|---|---|---|
| Eren Kadir Çevik (leader) | @erenkadircevik | bookings, payments, certificates | Repo, integration, submission |
| Muhammed Yusuf Yıldız| @myytimes | instructors, locations, sessions, session_meetings | Flask platform |
| Eren Oğuz | @erenogz| workshops, workshop_media, coupons | UI and search |
| Eray Sezgin Sarıdağ| @… | categories, waitlist_entries, reviews | Scheduling, constraint tests |
| Ömer Faruk Kaya | @… | users, instructor_applications, audit_logs | Database build and seed |

## Decisions
1. PostgreSQL 16 in Docker (container `fabersql-db`)
2. psycopg2 with a connection pool; raw SQL with %s parameters only
3. Jinja2 + Bootstrap 5
4. Login with Flask's session cookie
5. bcrypt passwords
6. Flask connects as `fabersql_app`; DDL runs as `fabersql_owner`

## Run it
(will be added: docker compose, venv, reset_db, flask run etc.)

## Work plan
(will be added)



*--Made by team FaberSQL with ❤︎ and just a little bit of stress · Fall 2026--*
