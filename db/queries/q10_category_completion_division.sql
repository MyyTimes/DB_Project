-- Q-10 · Users who completed every subcategory of a main category (Ömer Faruk Kaya)
-- Related FRs: FR-02, FR-07, FR-08, FR-14, FR-15
-- Tables:      users, categories, workshops, sessions, bookings
-- Technique:   Relational division (universal quantification) using double NOT EXISTS.
--              No other complex query in the project uses relational division
--              (Q-01/Q-09 use WITH RECURSIVE, Q-02 uses CTEs, Q-04 uses FILTER,
--              Q-06/Q-09 use window functions, Q-11 uses LATERAL joins).
-- Why:         SQL has no FOR ALL operator. To find "users who attended at least one
--              CONFIRMED workshop in EVERY active subcategory of a main category", we
--              express it as: "there is NO active subcategory of the main category
--              for which the user has NO attended CONFIRMED booking".
--              The leading EXISTS guard prevents a main category with zero subcategories
--              from vacuously matching every user.
-- Run:         docker exec -i fabersql-db psql -U fabersql_owner -d fabersql < db/queries/q10_category_completion_division.sql

\set main_category ''

SELECT
    mc.category_id  AS main_category_id,
    mc.name         AS main_category,
    u.user_id,
    u.full_name,
    u.email,
    (
        SELECT COUNT(*)
        FROM categories sub_cnt
        WHERE sub_cnt.parent_id = mc.category_id
          AND sub_cnt.is_deleted = FALSE
    ) AS total_subcategories,
    (
        SELECT COUNT(DISTINCT b.booking_id)
        FROM bookings b
        JOIN sessions s   ON s.session_id = b.session_id
        JOIN workshops w  ON w.workshop_id = s.workshop_id
        JOIN categories c ON c.category_id = w.category_id
        WHERE b.user_id = u.user_id
          AND b.status = 'CONFIRMED'
          AND b.is_attended = TRUE
          AND c.parent_id = mc.category_id
          AND c.is_deleted = FALSE
    ) AS attended_bookings_in_category
FROM users u
CROSS JOIN categories mc
WHERE u.is_deleted = FALSE
  AND u.is_banned = FALSE
  AND mc.parent_id IS NULL
  AND mc.is_deleted = FALSE
  AND (NULLIF(:'main_category', '') IS NULL OR mc.name = :'main_category')
  -- Guard: the main category must have at least one active subcategory
  AND EXISTS (
      SELECT 1
      FROM categories sub_any
      WHERE sub_any.parent_id = mc.category_id
        AND sub_any.is_deleted = FALSE
  )
  -- Relational division: NO active subcategory is missing an attended booking by this user
  AND NOT EXISTS (
      SELECT 1
      FROM categories sub
      WHERE sub.parent_id = mc.category_id
        AND sub.is_deleted = FALSE
        AND NOT EXISTS (
            SELECT 1
            FROM bookings b
            JOIN sessions s  ON s.session_id = b.session_id
            JOIN workshops w ON w.workshop_id = s.workshop_id
            WHERE b.user_id = u.user_id
              AND b.status = 'CONFIRMED'
              AND b.is_attended = TRUE
              AND w.category_id = sub.category_id
        )
  )
ORDER BY mc.name, attended_bookings_in_category DESC, u.user_id;
