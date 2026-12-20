-- Q-09 · Top rated workshops per main category (Eray Sezgin Sarıdağ)
-- Related FRs: FR-07, FR-15
-- Tables:      categories, workshops, sessions, bookings, reviews
-- Technique:   WITH RECURSIVE category tree, HAVING on the review count, DENSE_RANK() per main category
-- Flask:       /search/top-rated (app/blueprints/search)
\set min_reviews 2
\set top_n 3

WITH RECURSIVE tree AS (
    SELECT category_id, category_id AS root_id, name AS root_name
    FROM categories
    WHERE parent_id IS NULL AND NOT is_deleted
    UNION ALL
    SELECT c.category_id, t.root_id, t.root_name
    FROM categories c
    JOIN tree t ON c.parent_id = t.category_id
    WHERE NOT c.is_deleted
),
workshop_rating AS (
    SELECT s.workshop_id, ROUND(AVG(r.rating), 2) AS avg_rating, COUNT(*) AS review_count
    FROM reviews r
    JOIN bookings b ON b.booking_id = r.booking_id
    JOIN sessions s ON s.session_id = b.session_id
    GROUP BY s.workshop_id
    HAVING COUNT(*) >= :min_reviews
),
ranked AS (
    SELECT t.root_name AS main_category, w.workshop_id, w.title, wr.avg_rating, wr.review_count,
           DENSE_RANK() OVER (PARTITION BY t.root_id ORDER BY wr.avg_rating DESC) AS rank_in_category
    FROM workshops w
    JOIN tree t             ON t.category_id = w.category_id
    JOIN workshop_rating wr ON wr.workshop_id = w.workshop_id
    WHERE NOT w.is_deleted
)
SELECT main_category, rank_in_category, workshop_id, title, avg_rating, review_count
FROM ranked
WHERE rank_in_category <= :top_n
ORDER BY main_category, rank_in_category, review_count DESC, workshop_id;