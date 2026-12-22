CATEGORY_TREE = """
    WITH RECURSIVE tree AS (
        SELECT category_id, parent_id, name, description,
               0 AS depth, ARRAY[name::text] AS path
        FROM categories
        WHERE parent_id IS NULL AND NOT is_deleted
        UNION ALL
        SELECT c.category_id, c.parent_id, c.name, c.description,
               t.depth + 1, t.path || c.name::text
        FROM categories c
        JOIN tree t ON c.parent_id = t.category_id
        WHERE NOT c.is_deleted
    )
    SELECT t.category_id, t.parent_id, t.name, t.description, t.depth,
           (SELECT COUNT(*) FROM workshops w
            WHERE w.category_id = t.category_id AND NOT w.is_deleted) AS workshop_count
    FROM tree t
    ORDER BY t.path
"""

GET_CATEGORY = """
    SELECT category_id, parent_id, name, description
    FROM categories
    WHERE category_id = %s AND NOT is_deleted
"""

INSERT_CATEGORY = """
    INSERT INTO categories (parent_id, name, description)
    VALUES (%(parent_id)s, %(name)s, %(description)s)
    RETURNING category_id
"""

UPDATE_CATEGORY = """
    UPDATE categories
    SET name = %(name)s, description = %(description)s, parent_id = %(parent_id)s
    WHERE category_id = %(category_id)s
      AND NOT is_deleted
      AND NOT EXISTS (
          WITH RECURSIVE subtree AS (
              SELECT category_id FROM categories WHERE category_id = %(category_id)s
              UNION ALL
              SELECT c.category_id
              FROM categories c
              JOIN subtree s ON c.parent_id = s.category_id
          )
          SELECT 1 FROM subtree WHERE category_id = %(parent_id)s
      )
    RETURNING category_id
"""

SOFT_DELETE_SUBTREE = """
    WITH RECURSIVE subtree AS (
        SELECT category_id FROM categories WHERE category_id = %s AND NOT is_deleted
        UNION ALL
        SELECT c.category_id
        FROM categories c
        JOIN subtree s ON c.parent_id = s.category_id
        WHERE NOT c.is_deleted
    )
    UPDATE categories SET is_deleted = TRUE
    WHERE category_id IN (SELECT category_id FROM subtree)
"""

CATEGORY_ACTIVE_WORKSHOPS = """
    WITH RECURSIVE subtree AS (
        SELECT category_id FROM categories WHERE category_id = %s AND NOT is_deleted
        UNION ALL
        SELECT c.category_id
        FROM categories c
        JOIN subtree t ON c.parent_id = t.category_id
        WHERE NOT c.is_deleted
    )
    SELECT COUNT(*) AS busy
    FROM workshops w
    WHERE w.category_id IN (SELECT category_id FROM subtree)
      AND NOT w.is_deleted
      AND EXISTS (
          SELECT 1
          FROM sessions s
          JOIN bookings b ON b.session_id = s.session_id
          WHERE s.workshop_id = w.workshop_id
            AND b.status = 'CONFIRMED'
            AND (SELECT MAX(m.end_time) FROM session_meetings m
                 WHERE m.session_id = s.session_id) > NOW()
      )
"""