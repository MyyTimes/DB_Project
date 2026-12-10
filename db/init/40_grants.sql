-- Runs last: gives the Flask role (fabersql_app) access to everything created above.
-- DDL stays with fabersql_owner; the app can only read and write rows.

-- Repeated here (also in 00_roles.sh) because scripts/reset_db.py drops and recreates
-- schema public, which wipes the schema grant, and it does not run .sh files.
GRANT USAGE ON SCHEMA public TO fabersql_app;

GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES    IN SCHEMA public TO fabersql_app;
GRANT USAGE, SELECT                  ON ALL SEQUENCES IN SCHEMA public TO fabersql_app;
GRANT EXECUTE                        ON ALL FUNCTIONS IN SCHEMA public TO fabersql_app;

-- NFR-10: audit_logs is append-only for the application (no UPDATE / DELETE, not even for admins).
DO $$
BEGIN
    IF to_regclass('public.audit_logs') IS NOT NULL THEN
        REVOKE UPDATE, DELETE, TRUNCATE ON audit_logs FROM fabersql_app;
    END IF;
END
$$;

-- Archive tables (18_archive.sql, NFR-08) are a frozen history: the web app may read them
-- but not change them. The procedure needs no line here: GRANT ... ON ALL FUNCTIONS does not
-- cover procedures, and 18_archive.sql revokes EXECUTE from PUBLIC.
REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON
    sessions_archive, session_meetings_archive, bookings_archive, payments_archive,
    reviews_archive, certificates_archive, meeting_attendance_archive
FROM fabersql_app;
