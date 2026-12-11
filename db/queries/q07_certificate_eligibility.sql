-- Q-07 · Certificate eligibility and attendance gaps (Eren Kadir Çevik) · FR-14, NFR-02
-- Tables:      bookings, session_meetings, meeting_attendance, sessions, workshops, users
-- Technique:   Part A: COUNT(*) FILTER + HAVING with a ratio threshold, NULLIF, CEIL for the missing lessons.
--              Part B: gaps and islands with LAG() and a running SUM() OVER to find runs of absences.
-- Why:         NFR-02 gives a certificate only for a CONFIRMED and attended booking. Since M3 a booking
--              counts as attended when the user was present at >= 80 % of the lessons (meeting_attendance,
--              see docs/M2_revisions.md).
--              Part A lists participants of finished groups who came at least once but stayed under
--              the limit, closest to the limit first, with the number of lessons they were short.
--              Part B finds participants who missed 3 or more lessons in a row and whether they came
--              back, the clearest sign that someone dropped out; an instructor can act on it early.
-- Flask:       not used by a page yet (planned for M4). Part A will be a section on the instructor's
--              attendance page, filtered to the instructor's own finished groups; Part B will warn the
--              instructor about participants with 3 or more absences in a row in their groups.
-- Run:         docker exec -i fabersql-db psql -U fabersql_owner -d fabersql < db/queries/q07_certificate_eligibility.sql

-- Difference from Q-03: Q-03 is one instructor's to-do view: a summary row per finished group and
--              the attended users still waiting for a certificate, read from the stored
--              bookings.is_attended flag with a LEFT JOIN ... IS NULL anti-join.
--              Q-07 looks at all groups and works on raw meeting_attendance: who missed the 80 % rule
--              and by how many lessons, and who missed several lessons in a row.


-- Part A: participants of finished groups who missed the 80 % rule, closest to the limit first
WITH lessons AS(
    SELECT session_id, COUNT(*) AS total_lesson, MAX(end_time) AS ended
    FROM session_meetings
    GROUP BY session_id
)
SELECT w.title, s.group_name, u.full_name, 
        COUNT(*) FILTER(WHERE a.is_present) AS present,
        l.total_lesson AS lessons,
        ROUND(100.0 * COUNT(*) FILTER (WHERE a.is_present) / NULLIF(l.total_lesson, 0), 1) AS atd_rate,
        CEIL(0.8 * l.total_lesson) - COUNT(*) FILTER (WHERE a.is_present) AS lessons_short
FROM bookings b
JOIN lessons l              ON l.session_id = b.session_id
JOIN sessions s             ON s.session_id = b.session_id
JOIN workshops w            ON w.workshop_id = s.workshop_id
JOIN users u                ON u.user_id=b.user_id
JOIN meeting_attendance a   ON a.booking_id=b.booking_id
WHERE b.status='CONFIRMED' AND l.ended < NOW()
GROUP BY b.booking_id, w.title, s.group_name, u.full_name, l.total_lesson
HAVING COUNT(*) FILTER(WHERE a.is_present)<0.8*l.total_lesson
    AND COUNT(*) FILTER (WHERE a.is_present) > 0          -- came at least once
ORDER BY lessons_short, atd_rate DESC, lessons DESC, w.title
LIMIT 20;

-- Part B: participants who missed at least 3 lessons in a row (gaps and islands)
WITH lesson_no AS (               -- number the lessons of every group: 1, 2, 3, ...
    SELECT meeting_id, session_id,
           ROW_NUMBER() OVER (PARTITION BY session_id ORDER BY start_time) AS lesson_no,
           COUNT(*)     OVER (PARTITION BY session_id)                     AS lessons
    FROM session_meetings
),
marks AS (                        -- each attendance mark next to the previous mark of the same booking
    SELECT b.booking_id, b.user_id, b.session_id, n.lesson_no, n.lessons, a.is_present,
           LAG(a.is_present) OVER (PARTITION BY b.booking_id ORDER BY n.lesson_no) AS prev_present
    FROM bookings b
    JOIN meeting_attendance a ON a.booking_id = b.booking_id
    JOIN lesson_no n          ON n.meeting_id = a.meeting_id
    WHERE b.status = 'CONFIRMED'
),
runs AS (                         -- a new run starts whenever present/absent changes
    SELECT *,
           SUM(CASE WHEN is_present = prev_present THEN 0 ELSE 1 END)
               OVER (PARTITION BY booking_id ORDER BY lesson_no) AS run_no
    FROM marks
),
absence_runs AS (
    SELECT booking_id, user_id, session_id, lessons,
           MIN(lesson_no) AS first_missed, MAX(lesson_no) AS last_missed, COUNT(*) AS missed_in_a_row
    FROM runs
    WHERE NOT is_present
    GROUP BY booking_id, user_id, session_id, lessons, run_no
    HAVING COUNT(*) >= 3
)
SELECT w.title, s.group_name, u.full_name,
       r.missed_in_a_row,
       'lessons ' || r.first_missed || '-' || r.last_missed || ' of ' || r.lessons AS missed_lessons,
       EXISTS (SELECT 1 FROM runs x
               WHERE x.booking_id = r.booking_id AND x.is_present
                 AND x.lesson_no > r.last_missed)  AS came_back
FROM absence_runs r
JOIN sessions s  ON s.session_id  = r.session_id
JOIN workshops w ON w.workshop_id = s.workshop_id
JOIN users u     ON u.user_id     = r.user_id
ORDER BY r.missed_in_a_row DESC, came_back, w.title, u.full_name
LIMIT 20;