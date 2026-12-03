-- Q-02 · Instructor dashboard (Muhammed Yusuf) · per-workshop sessions, bookings, earnings, occupancy, rating
-- Status: runs on seed data and is used by GET /instructors/<id>/dashboard
--         (app/blueprints/instructors/queries.py, INSTRUCTOR_DASHBOARD).
--         Bookings, payments and reviews columns stay 0 / NULL until their seed is added.
-- The script picks the instructor with the most active workshops; in the app it is the logged-in instructor.
SELECT instructor_id AS iid
FROM workshops WHERE NOT is_deleted
GROUP BY instructor_id ORDER BY COUNT(*) DESC, instructor_id LIMIT 1 \gset

WITH my_workshops AS (
    SELECT workshop_id, title, price
    FROM workshops
    WHERE instructor_id = :iid AND is_deleted = FALSE
),
seat_stats AS (           -- capacity filled across all groups of a workshop
    SELECT s.workshop_id,
           COUNT(*)                                  AS session_count,
           SUM(s.capacity)                           AS total_seats,
           SUM(s.capacity - s.remaining_capacity)    AS taken_seats
    FROM sessions s
    WHERE s.workshop_id IN (SELECT workshop_id FROM my_workshops)
    GROUP BY s.workshop_id
),
booking_stats AS (
    SELECT s.workshop_id, COUNT(*) AS confirmed_bookings
    FROM sessions s
    JOIN bookings b ON b.session_id = s.session_id
    WHERE s.workshop_id IN (SELECT workshop_id FROM my_workshops)
      AND b.status = 'CONFIRMED'
    GROUP BY s.workshop_id
),
earnings AS (             -- only approved payments count as money earned
    SELECT s.workshop_id, SUM(p.amount) AS earned
    FROM sessions s
    JOIN bookings b ON b.session_id = s.session_id
    JOIN payments p ON p.booking_id = b.booking_id
    WHERE s.workshop_id IN (SELECT workshop_id FROM my_workshops)
      AND p.status = 'APPROVED'
    GROUP BY s.workshop_id
),
ratings AS (
    SELECT s.workshop_id, ROUND(AVG(r.rating), 2) AS avg_rating, COUNT(*) AS review_count
    FROM sessions s
    JOIN bookings b ON b.session_id = s.session_id
    JOIN reviews r  ON r.booking_id = b.booking_id
    WHERE s.workshop_id IN (SELECT workshop_id FROM my_workshops)
    GROUP BY s.workshop_id
)
SELECT w.workshop_id, w.title, w.price,
       COALESCE(ss.session_count, 0)       AS session_count,
       COALESCE(bs.confirmed_bookings, 0)  AS confirmed_bookings,
       COALESCE(e.earned, 0)               AS earned,
       COALESCE(ss.taken_seats, 0)         AS taken_seats,
       COALESCE(ss.total_seats, 0)         AS total_seats,
       CASE WHEN ss.total_seats > 0
            THEN ROUND(100.0 * ss.taken_seats / ss.total_seats, 1) END AS occupancy_pct,
       r.avg_rating,
       COALESCE(r.review_count, 0)         AS review_count
FROM my_workshops w
LEFT JOIN seat_stats    ss ON ss.workshop_id = w.workshop_id
LEFT JOIN booking_stats bs ON bs.workshop_id = w.workshop_id
LEFT JOIN earnings      e  ON e.workshop_id  = w.workshop_id
LEFT JOIN ratings       r  ON r.workshop_id  = w.workshop_id
ORDER BY earned DESC, w.title;
