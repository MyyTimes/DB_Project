-- Q-03 · Attendance and certificate status of an instructor's finished groups (Eren Kadir Çevik) · FR-14, NFR-02
-- Tables: sessions, session_meetings, workshops, bookings, meeting_attendance, users, certificates
-- Technique:   CTE with HAVING MAX(end_time) < NOW() to keep only finished groups;
--              COUNT(...) FILTER for confirmed / reached-80 % / certified counts per group;
--              LEFT JOIN ... IS NULL (anti-join) for participants still without a certificate;
--              psql \gset to pick the instructor with the most groups as the example.
-- Why:         FR-14 lets the instructor take attendance and issue certificates; NFR-02 gives
--              a certificate only for a CONFIRMED booking present at >= 80 % of the lessons of a
--              finished group (see docs/M2_revisions.md).
--              Part A gives the instructor one summary row per finished group; Part B lists who
--              reached 80 % but has not been certified yet.
-- Flask:       "My groups" page (bookings.my_groups): GROUP_SUMMARY and WAITING_CERTIFICATES in
--              app/blueprints/bookings/queries.py. An instructor sees their own groups, an admin all
--              groups. Each group links to its attendance page and has an "Issue" button.
-- Run:         docker exec -i fabersql-db psql -U fabersql_owner -d fabersql < db/queries/q03_attendance_certificates.sql

-- Difference from Q-07: Q-03 is the instructor's to-do view: who reached 80 % and still needs a
--              certificate. Q-07 shows the other side: who missed the 80 % rule and by how many
--              lessons, and who missed 3 or more lessons in a row (LAG, gaps and islands).
--              Both count presence from meeting_attendance with the same rule as REFRESH_ATTENDED.

SELECT w.instructor_id AS iid
FROM workshops w JOIN sessions s ON s.workshop_id = w.workshop_id
GROUP BY w.instructor_id 
ORDER BY COUNT(*) DESC 
LIMIT 1 \gset

-- Part A: one row per finished session of the instructor; groups with certificates to issue first
WITH finished AS (
    SELECT s.session_id, w.title, s.group_name, COUNT(m.meeting_id) AS lessons, MAX(m.end_time) AS ended_at
    FROM sessions s
    JOIN workshops w ON w.workshop_id = s.workshop_id
    JOIN session_meetings m ON m.session_id = s.session_id
    WHERE w.instructor_id = :iid
    GROUP BY s.session_id, w.title, s.group_name
    HAVING MAX(m.end_time) < NOW()
),
per_booking AS(
  SELECT b.booking_id, b.session_id,
      COUNT(a.meeting_id) FILTER (WHERE a.is_present) AS came
  FROM bookings b
  JOIN finished f ON f.session_id = b.session_id
  LEFT JOIN meeting_attendance a ON a.booking_id=b.booking_id
  WHERE b.status = 'CONFIRMED'
  GROUP BY b.booking_id, b.session_id
)
SELECT f.session_id, f.title, f.group_name,f.lessons, f.ended_at,
       COUNT(p.booking_id) AS confirmed,
       COUNT(p.booking_id) FILTER (WHERE p.came >= 0.8 * f.lessons) AS reached,
       COUNT(c.certificate_id) AS certified
FROM finished f
LEFT JOIN per_booking p ON p.session_id = f.session_id
LEFT JOIN certificates c ON c.booking_id = p.booking_id
GROUP BY f.session_id, f.title, f.group_name, f.lessons, f.ended_at
ORDER BY COUNT(p.booking_id) FILTER (WHERE p.came >=0.8 * f.lessons) - COUNT(c.certificate_id) DESC,
          f.ended_at DESC;

-- Part B: participants who reached 80 % of a finished group but have no certificate yet
WITH lessons AS (
    SELECT session_id, COUNT(*) AS lessons
    FROM session_meetings
    GROUP BY session_id
    HAVING MAX(end_time) < NOW()
)
SELECT s.session_id, w.title, s.group_name, u.full_name,
       COUNT(*) FILTER (WHERE a.is_present) AS came, l.lessons
FROM bookings b
JOIN lessons l            ON l.session_id  = b.session_id
JOIN sessions s           ON s.session_id  = b.session_id
JOIN workshops w          ON w.workshop_id = s.workshop_id
JOIN users u              ON u.user_id     = b.user_id
JOIN meeting_attendance a ON a.booking_id  = b.booking_id
LEFT JOIN certificates c  ON c.booking_id  = b.booking_id
WHERE w.instructor_id = :iid
  AND b.status = 'CONFIRMED'
  AND c.certificate_id IS NULL
GROUP BY b.booking_id, s.session_id, w.title, s.group_name, u.full_name, l.lessons
HAVING COUNT(*) FILTER (WHERE a.is_present) >= 0.8 * l.lessons
ORDER BY s.session_id, u.full_name;