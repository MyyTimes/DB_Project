-- crud/workshops.sql (Eren) · C, R, U, soft D on workshops
BEGIN;
SELECT user_id AS iid FROM instructors ORDER BY user_id LIMIT 1 \gset
SELECT category_id AS cid FROM categories WHERE parent_id IS NOT NULL ORDER BY category_id LIMIT 1 \gset

\echo '--- C'
INSERT INTO workshops (instructor_id, category_id, title, description, price, duration_minutes)
VALUES (:iid, :cid, 'Raku Firing Weekend', 'Two days of glazing and outdoor raku firing.', 1450, 180)
RETURNING workshop_id \gset

\echo '--- R: detail with category and instructor name'
SELECT w.workshop_id, w.title, c.name AS category, u.full_name AS instructor, w.price, w.duration_minutes
FROM workshops w
JOIN categories c ON c.category_id = w.category_id
JOIN users u      ON u.user_id     = w.instructor_id
WHERE w.workshop_id = :workshop_id;

\echo '--- U: new price'
UPDATE workshops SET price = 1350 WHERE workshop_id = :workshop_id RETURNING workshop_id, price;

\echo '--- D: soft delete -> the row stays, the listing hides it'
UPDATE workshops SET is_deleted = TRUE WHERE workshop_id = :workshop_id;
SELECT COUNT(*) AS still_listed FROM workshops WHERE workshop_id = :workshop_id AND NOT is_deleted;

ROLLBACK;