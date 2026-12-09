SORT_OPTIONS = {
    "date": "Soonest first",
    "price_asc": "Price: low to high",
    "price_desc": "Price: high to low",
    "rating": "Highest rated",
}

DEFAULT_SORT = "date"

SEARCH_SQL = """
WITH RECURSIVE subtree AS (
    SELECT category_id
    FROM categories
    WHERE NOT is_deleted
      AND ((%(category_id)s::int IS NULL AND parent_id IS NULL)
           OR category_id = %(category_id)s)
    UNION ALL
    SELECT c.category_id
    FROM categories c
    JOIN subtree s ON c.parent_id = s.category_id
    WHERE NOT c.is_deleted
),
upcoming AS (
    SELECT DISTINCT ON (s.workshop_id)
           s.workshop_id, s.session_id, m.start_time AS next_meeting, l.city,
           s.remaining_capacity AS seats_left
    FROM session_meetings m
    JOIN sessions s  ON s.session_id  = m.session_id
    JOIN locations l ON l.location_id = s.location_id
    WHERE m.start_time > NOW()
      AND m.start_time >= %(date_from)s::date
      AND m.start_time <  %(date_to)s::date + 1
      AND (%(city)s::text IS NULL OR l.city = %(city)s)
      AND (%(only_available)s::boolean IS NOT TRUE OR s.remaining_capacity > 0)
    ORDER BY s.workshop_id, m.start_time
),
rating AS (
    SELECT s.workshop_id, ROUND(AVG(r.rating), 2) AS avg_rating, COUNT(*) AS review_count
    FROM reviews r
    JOIN bookings b ON b.booking_id = r.booking_id
    JOIN sessions s ON s.session_id = b.session_id
    GROUP BY s.workshop_id
)
SELECT w.workshop_id, w.title, c.name AS category, w.price, w.duration_minutes,
       u.session_id, u.next_meeting,
       u.next_meeting AT TIME ZONE 'Europe/Istanbul' AS next_meeting_local,
       u.city, u.seats_left,
       r.avg_rating, COALESCE(r.review_count, 0) AS review_count
FROM workshops w
JOIN categories c  ON c.category_id = w.category_id
JOIN upcoming u    ON u.workshop_id = w.workshop_id
LEFT JOIN rating r ON r.workshop_id = w.workshop_id
WHERE w.category_id IN (SELECT category_id FROM subtree)
  AND NOT w.is_deleted AND NOT c.is_deleted
  AND (%(q)s::text IS NULL OR w.title ILIKE '%%' || %(q)s || '%%')
  AND w.price BETWEEN %(min_price)s AND %(max_price)s
  AND (%(min_rating)s::numeric IS NULL OR r.avg_rating >= %(min_rating)s)
ORDER BY
    CASE WHEN %(sort)s = 'price_asc'  THEN w.price END ASC,
    CASE WHEN %(sort)s = 'price_desc' THEN w.price END DESC,
    CASE WHEN %(sort)s = 'rating'     THEN r.avg_rating END DESC NULLS LAST,
    u.next_meeting, w.workshop_id
LIMIT %(limit)s OFFSET %(offset)s
"""