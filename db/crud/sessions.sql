-- crud/sessions.sql (Muhammed Yusuf) · full C, R, U, D on sessions and session_meetings
-- A session (group) and its lesson dates are always created together, in one transaction.
-- Run: docker exec -i fabersql-db psql -U fabersql_owner -d fabersql < db/crud/sessions.sql
BEGIN;

SELECT w.workshop_id AS wid, w.instructor_id AS iid, w.duration_minutes AS dur
FROM workshops w WHERE NOT w.is_deleted ORDER BY w.workshop_id LIMIT 1 \gset
SELECT location_id AS lid FROM locations ORDER BY location_id LIMIT 1 \gset

-- New group: Tuesdays and Thursdays at 19:00 (Turkey time) for 4 weeks, starting in a year
\set first_day '(CURRENT_DATE + 365)'
\set last_day  '(CURRENT_DATE + 365 + 27)'

\echo '--- C 1/3: lock the instructor so two requests cannot schedule overlapping lessons'
SELECT user_id FROM instructors WHERE user_id = :iid FOR UPDATE;

\echo '--- C 2/3: overlap check (must be false before inserting)'
SELECT EXISTS (
    SELECT 1
    FROM session_meetings m
    JOIN sessions s  ON s.session_id  = m.session_id
    JOIN workshops w ON w.workshop_id = s.workshop_id
    JOIN (SELECT (d::date + TIME '19:00') AT TIME ZONE 'Europe/Istanbul' AS start_time
          FROM generate_series(:first_day, :last_day, INTERVAL '1 day') AS d
          WHERE EXTRACT(ISODOW FROM d) IN (2, 4)) new_m
      ON m.start_time < new_m.start_time + make_interval(mins => :dur)
     AND new_m.start_time < m.end_time
    WHERE w.instructor_id = :iid
) AS has_overlap;

\echo '--- C 3/3: insert the session, then one meeting per Tuesday and Thursday'
INSERT INTO sessions (workshop_id, location_id, group_name, capacity, remaining_capacity)
VALUES (:wid, :lid, 'Tue–Thu 19:00 group', 12, 12)
RETURNING session_id \gset

INSERT INTO session_meetings (session_id, start_time, end_time)
SELECT :session_id,
       (d::date + TIME '19:00') AT TIME ZONE 'Europe/Istanbul',
       (d::date + TIME '19:00') AT TIME ZONE 'Europe/Istanbul' + make_interval(mins => :dur)
FROM generate_series(:first_day, :last_day, INTERVAL '1 day') AS d
WHERE EXTRACT(ISODOW FROM d) IN (2, 4)      -- 2 = Tuesday, 4 = Thursday
RETURNING meeting_id, start_time AT TIME ZONE 'Europe/Istanbul' AS start_tr;

\echo '--- R: the session with its workshop, location and lesson span'
SELECT s.session_id, w.title, s.group_name, l.venue_name, l.city,
       s.capacity, s.remaining_capacity,
       COUNT(m.meeting_id)                                   AS lessons,
       MIN(m.start_time) AT TIME ZONE 'Europe/Istanbul'      AS first_lesson,
       MAX(m.end_time)   AT TIME ZONE 'Europe/Istanbul'      AS last_lesson
FROM sessions s
JOIN workshops w ON w.workshop_id = s.workshop_id
JOIN locations l ON l.location_id = s.location_id
JOIN session_meetings m ON m.session_id = s.session_id
WHERE s.session_id = :session_id
GROUP BY s.session_id, w.title, l.venue_name, l.city;

\echo '--- U: raise the capacity; remaining_capacity moves by the same amount'
UPDATE sessions
SET remaining_capacity = remaining_capacity + (15 - capacity),
    capacity           = 15
WHERE session_id = :session_id
RETURNING session_id, capacity, remaining_capacity;

\echo '--- U: move one lesson by a day'
UPDATE session_meetings
SET start_time = start_time + INTERVAL '1 day',
    end_time   = end_time   + INTERVAL '1 day'
WHERE meeting_id = (SELECT MIN(meeting_id) FROM session_meetings WHERE session_id = :session_id)
RETURNING meeting_id, start_time AT TIME ZONE 'Europe/Istanbul' AS new_start_tr;

\echo '--- C: add one extra lesson a week after the last one'
INSERT INTO session_meetings (session_id, start_time, end_time)
SELECT session_id, MAX(start_time) + INTERVAL '7 days', MAX(end_time) + INTERVAL '7 days'
FROM session_meetings
WHERE session_id = :session_id
GROUP BY session_id
RETURNING meeting_id, start_time AT TIME ZONE 'Europe/Istanbul' AS start_tr;

\echo '--- D: cancel that lesson again (only lessons that have not started)'
DELETE FROM session_meetings
WHERE meeting_id = (SELECT MAX(meeting_id) FROM session_meetings WHERE session_id = :session_id)
  AND start_time > NOW()
RETURNING meeting_id;

\echo '--- D: deleting the session also deletes its lessons (ON DELETE CASCADE)'
DELETE FROM sessions WHERE session_id = :session_id RETURNING session_id;
SELECT COUNT(*) AS lessons_left FROM session_meetings WHERE session_id = :session_id;

ROLLBACK;
