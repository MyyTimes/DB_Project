--Eray Sezgin Sarıdağ
--Her şey BEGIN ... ROLLBACK içinde olduğu için bu kod tekrar tekrar çalıştırılabilir.

BEGIN;

\echo 'Create Examples'
INSERT INTO categories (name, description)
VALUES ('Outdoor', 'Workshops held outside')
RETURNING category_id AS main_id \gset

INSERT INTO categories (parent_id, name)
VALUES (:main_id, 'Gardening'), (:main_id, 'Bushcraft')
RETURNING category_id, parent_id, name;


\echo 'Read Example'
WITH RECURSIVE tree AS (
    SELECT category_id, parent_id, name, 0 AS depth
    FROM categories
    WHERE category_id = :main_id
    UNION ALL
    SELECT c.category_id, c.parent_id, c.name, t.depth + 1
    FROM categories c
    JOIN tree t ON c.parent_id = t.category_id
    WHERE NOT c.is_deleted
)
SELECT repeat('  ', depth) || name AS category, category_id, depth
FROM tree
ORDER BY depth, name;


\echo 'Update Example'
UPDATE categories SET name = 'Outdoor & Nature'
WHERE category_id = :main_id
RETURNING category_id, name;


\echo '(Soft) Delete Example'
UPDATE categories SET is_deleted = TRUE
WHERE category_id = :main_id OR parent_id = :main_id
RETURNING category_id, name, is_deleted;


\echo '(Hard) DELETE Example, but it is forbidden'
DELETE FROM categories WHERE category_id = :main_id;

ROLLBACK;