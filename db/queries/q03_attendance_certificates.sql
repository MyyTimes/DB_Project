-- Q-03 · Attendance and certificate status of an instructor's finished groups (Eren Kadir Çevik) · FR-14, NFR-02
-- Tables: sessions, session_meetings, workshops, bookings, users, certificates
-- Technique:   CTE with HAVING MAX(end_time) < NOW() to keep only finished groups;
--              COUNT(...) FILTER for confirmed / attended / certified counts per group;
--              LEFT JOIN ... IS NULL (anti-join) for attended users still without a certificate;
--              psql \gset to pick the instructor with the most groups as the example.
-- Why:         FR-14 lets the instructor take attendance and issue certificates; NFR-02 gives
--              a certificate only for a CONFIRMED and attended booking; since M3 "attended" means present
--              at >= 80 % of the lessons of a finished group (see docs/M2_revisions.md).
--              Part A gives the instructor one summary row per finished group; Part B lists who
--              reached 80 % but has not been certified yet.
-- Flask:       the attendance page of one group (bookings.attendance) uses ATTENDANCE_SUMMARY in
--              app/blueprints/bookings/queries.py: the per-participant version of this report for a
--              single group, counted from meeting_attendance, with the certificate code if issued.
--              The group-level summary and the waiting list of Part A/B are planned for M4.
-- Run:         docker exec -i fabersql-db psql -U fabersql_owner -d fabersql < db/queries/q03_attendance_certificates.sql

-- Difference from Q-07: Q-03 is the instructor's to-do view (who still needs a certificate),
--              based on the stored is_attended flag. Q-07 works on raw meeting_attendance:
--              who missed the 80 % rule and by how many lessons, and who missed 3 or more
--              lessons in a row (LAG, gaps and islands).

SELECT w.instructor_id AS iid
FROM workshops w JOIN sessions s ON s.workshop_id = w.workshop_id
GROUP BY w.instructor_id 
ORDER BY COUNT(*) DESC 
LIMIT 1 \gset

--Part A: one row per finished session of the instructor
WITH finished AS (
    SELECT s.session_id, w.title, s.group_name, MAX(m.end_time) AS ended_at
    FROM sessions s
    JOIN workshops w ON w.workshop_id = s.workshop_id
    JOIN session_meetings m ON m.session_id = s.session_id
    WHERE w.instructor_id = :iid
    GROUP BY s.session_id, w.title, s.group_name
    HAVING MAX(m.end_time) < NOW()
)
SELECT f.session_id, f.title, f.group_name, f.ended_at,
       COUNT(b.booking_id) FILTER (WHERE b.status = 'CONFIRMED') AS confirmed,
       COUNT(b.booking_id) FILTER (WHERE b.is_attended)          AS attended,
       COUNT(c.certificate_id)                                   AS certified
FROM finished f
LEFT JOIN bookings b     ON b.session_id = f.session_id
LEFT JOIN certificates c ON c.booking_id = b.booking_id
GROUP BY f.session_id, f.title, f.group_name, f.ended_at
ORDER BY f.ended_at DESC;

-- Part B: attended users still waiting for a certificate
SELECT s.session_id, w.title, u.user_id, u.full_name, u.email
FROM bookings b
JOIN users u             ON u.user_id     = b.user_id
JOIN sessions s          ON s.session_id  = b.session_id
JOIN workshops w         ON w.workshop_id = s.workshop_id
LEFT JOIN certificates c ON c.booking_id  = b.booking_id
WHERE w.instructor_id = :iid
  AND b.status = 'CONFIRMED' AND b.is_attended
  AND c.certificate_id IS NULL
ORDER BY s.session_id, u.full_name;