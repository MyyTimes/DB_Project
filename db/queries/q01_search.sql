--Search workshops with filters
\set cat 1
\set q ''
\set min_price 0
\set max_price 5000
\set date_from '2026-12-01'
\set date_to '2027-12-31'
\set city ''
\set min_rating 0
\set only_available false

WITH RECURSIVE subtree AS (
    SELECT category_id FROM categories WHERE category_id = :cat AND NOT is_deleted
    UNION ALL
    SELECT c.category_id FROM categories c JOIN subtree s ON c.parent_id = s.category_id
    WHERE NOT c.is_deleted
),
upcoming AS (
    SELECT DISTINCT ON (s.workshop_id)
           s.workshop_id, m.start_time AS next_meeting, l.city,
           s.remaining_capacity AS seats_left
    FROM session_meetings m
    JOIN sessions s  ON s.session_id  = m.session_id
    JOIN locations l ON l.location_id = s.location_id
    WHERE m.start_time > NOW()
      AND m.start_time >= :'date_from'::date
      AND m.start_time <  :'date_to'::date + 1
      AND (:'city' = '' OR l.city = :'city')
      AND (NOT :only_available OR s.remaining_capacity > 0)
    ORDER BY s.workshop_id, m.start_time
),
rating AS (
    SELECT s.workshop_id, ROUND(AVG(r.rating), 2) AS avg_rating, COUNT(*) AS review_count
    FROM reviews r
    JOIN bookings b ON b.booking_id = r.booking_id
    JOIN sessions s ON s.session_id = b.session_id
    GROUP BY s.workshop_id
)
SELECT w.workshop_id, w.title, c.name AS category, w.price,
       u.next_meeting, u.city, u.seats_left,
       r.avg_rating, COALESCE(r.review_count, 0) AS review_count
FROM workshops w
JOIN categories c  ON c.category_id = w.category_id
JOIN upcoming u    ON u.workshop_id = w.workshop_id
LEFT JOIN rating r ON r.workshop_id = w.workshop_id
WHERE w.category_id IN (SELECT category_id FROM subtree)
  AND NOT w.is_deleted AND NOT c.is_deleted
  AND (:'q' = '' OR w.title ILIKE '%' || :'q' || '%')
  AND w.price BETWEEN :min_price AND :max_price
  AND (:min_rating = 0 OR r.avg_rating >= :min_rating)
ORDER BY u.next_meeting
LIMIT 20 OFFSET 0;