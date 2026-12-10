-- Archive tables and archive_old_sessions() · NFR-08
-- Owner: Muhammed Yusuf Yıldız
-- Sessions whose last lesson ended more than p_older_than ago are moved, with all their
-- rows, into *_archive tables in one transaction: either everything moves or nothing does.
-- Depends on: sessions (09), session_meetings (10), bookings (12), payments (13),
--             reviews (15), certificates (16), meeting_attendance (17).
--
-- Archive tables copy the columns (LIKE) and keep the primary key, but no foreign keys or
-- CHECKs: they are a frozen history. If a column is added to a source table later, add it
-- here too, otherwise "INSERT ... SELECT x.*" in the procedure fails.
-- Waitlist entries are not archived: the queue of a finished group has no meaning, so they
-- are deleted with the session (ON DELETE CASCADE).

CREATE TABLE sessions_archive           (LIKE sessions,           PRIMARY KEY (session_id),
                                         archived_at TIMESTAMPTZ NOT NULL DEFAULT NOW());
CREATE TABLE session_meetings_archive   (LIKE session_meetings,   PRIMARY KEY (meeting_id),
                                         archived_at TIMESTAMPTZ NOT NULL DEFAULT NOW());
CREATE TABLE bookings_archive           (LIKE bookings,           PRIMARY KEY (booking_id),
                                         archived_at TIMESTAMPTZ NOT NULL DEFAULT NOW());
CREATE TABLE payments_archive           (LIKE payments,           PRIMARY KEY (payment_id),
                                         archived_at TIMESTAMPTZ NOT NULL DEFAULT NOW());
CREATE TABLE reviews_archive            (LIKE reviews,            PRIMARY KEY (review_id),
                                         archived_at TIMESTAMPTZ NOT NULL DEFAULT NOW());
CREATE TABLE certificates_archive       (LIKE certificates,       PRIMARY KEY (certificate_id),
                                         archived_at TIMESTAMPTZ NOT NULL DEFAULT NOW());
CREATE TABLE meeting_attendance_archive (LIKE meeting_attendance, PRIMARY KEY (booking_id, meeting_id),
                                         archived_at TIMESTAMPTZ NOT NULL DEFAULT NOW());

CREATE OR REPLACE PROCEDURE archive_old_sessions(p_older_than INTERVAL DEFAULT INTERVAL '2 years')
LANGUAGE plpgsql AS $$
DECLARE
    n_sessions INTEGER;
    n_bookings INTEGER;
BEGIN
    -- leftovers of an earlier call in the same transaction; pg_temp: only temp tables,
    -- never a real table that happens to have the same name
    IF to_regclass('pg_temp.old_s') IS NOT NULL THEN DROP TABLE pg_temp.old_s; END IF;
    IF to_regclass('pg_temp.old_b') IS NOT NULL THEN DROP TABLE pg_temp.old_b; END IF;

    -- the groups to move: their last lesson ended before the cut-off
    CREATE TEMP TABLE old_s ON COMMIT DROP AS
        SELECT session_id
        FROM session_meetings
        GROUP BY session_id
        HAVING MAX(end_time) < NOW() - p_older_than;
    CREATE TEMP TABLE old_b ON COMMIT DROP AS
        SELECT booking_id FROM bookings WHERE session_id IN (SELECT session_id FROM old_s);

    -- 1) copy
    INSERT INTO sessions_archive           SELECT x.*, NOW() FROM sessions x           WHERE x.session_id IN (SELECT session_id FROM old_s);
    INSERT INTO session_meetings_archive   SELECT x.*, NOW() FROM session_meetings x   WHERE x.session_id IN (SELECT session_id FROM old_s);
    INSERT INTO bookings_archive           SELECT x.*, NOW() FROM bookings x           WHERE x.booking_id IN (SELECT booking_id FROM old_b);
    INSERT INTO payments_archive           SELECT x.*, NOW() FROM payments x           WHERE x.booking_id IN (SELECT booking_id FROM old_b);
    INSERT INTO reviews_archive            SELECT x.*, NOW() FROM reviews x            WHERE x.booking_id IN (SELECT booking_id FROM old_b);
    INSERT INTO certificates_archive       SELECT x.*, NOW() FROM certificates x       WHERE x.booking_id IN (SELECT booking_id FROM old_b);
    INSERT INTO meeting_attendance_archive SELECT x.*, NOW() FROM meeting_attendance x WHERE x.booking_id IN (SELECT booking_id FROM old_b);

    -- 2) delete: children first (they are ON DELETE RESTRICT), then parents
    DELETE FROM meeting_attendance WHERE booking_id IN (SELECT booking_id FROM old_b);
    DELETE FROM certificates       WHERE booking_id IN (SELECT booking_id FROM old_b);
    DELETE FROM reviews            WHERE booking_id IN (SELECT booking_id FROM old_b);
    DELETE FROM payments           WHERE booking_id IN (SELECT booking_id FROM old_b);
    DELETE FROM bookings           WHERE booking_id IN (SELECT booking_id FROM old_b);
    DELETE FROM sessions           WHERE session_id IN (SELECT session_id FROM old_s);  -- meetings and waitlist CASCADE

    SELECT COUNT(*) INTO n_sessions FROM old_s;
    SELECT COUNT(*) INTO n_bookings FROM old_b;
    RAISE NOTICE 'archived % sessions and % bookings', n_sessions, n_bookings;
END $$;

-- maintenance job for the owner role (psql / cron), not for the web app
REVOKE EXECUTE ON PROCEDURE archive_old_sessions(INTERVAL) FROM PUBLIC;
