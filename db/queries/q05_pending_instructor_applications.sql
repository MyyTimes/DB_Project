-- Q-05 · Pending instructor applications for review (Ömer Faruk Kaya)
-- Related FRs: FR-03, FR-16
-- Returns all PENDING applications from non-banned, non-deleted users ordered by submitted_at,
-- enriched via correlated subqueries with attended bookings, prior rejected applications,
-- and average review rating.
-- Run: docker exec -i fabersql-db psql -U fabersql_owner -d fabersql < db/queries/q05_pending_instructor_applications.sql

SELECT
    ia.application_id,
    u.user_id,
    u.full_name,
    u.email,
    ia.background_info,
    ia.submitted_at,
    (
        SELECT COUNT(*)
        FROM bookings b
        WHERE b.user_id = ia.user_id
          AND b.status = 'CONFIRMED'
          AND b.is_attended = TRUE
    ) AS attended_workshops,
    (
        SELECT COUNT(*)
        FROM instructor_applications prev
        WHERE prev.user_id = ia.user_id
          AND prev.status = 'REJECTED'
    ) AS prior_rejections,
    (
        SELECT ROUND(AVG(r.rating), 2)
        FROM reviews r
        JOIN bookings b ON b.booking_id = r.booking_id
        WHERE b.user_id = ia.user_id
    ) AS avg_review_rating
FROM instructor_applications ia
JOIN users u ON u.user_id = ia.user_id
WHERE ia.status = 'PENDING'
  AND u.is_banned = FALSE
  AND u.is_deleted = FALSE
ORDER BY ia.submitted_at ASC;