-- FR-14, NFR-02 · tables: sessions, session_meetings, workshops, bookings, users, certificates
-- Status: parts A and B run on seed data. Left for M3: the attendance page.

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