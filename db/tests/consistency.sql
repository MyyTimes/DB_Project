-- tests/consistency.sql (Ömer Faruk Kaya) · Post-seed data consistency checks
-- Every check should return 0 violations on a valid database.
-- Run: docker exec -i fabersql-db psql -U fabersql_owner -d fabersql < db/tests/consistency.sql

SELECT 'instructors_without_instructor_role' AS check_name, COUNT(*) AS violations
FROM instructors i
JOIN users u ON u.user_id = i.user_id
WHERE u.role <> 'INSTRUCTOR'

UNION ALL
SELECT 'instructor_role_without_profile', COUNT(*)
FROM users u
LEFT JOIN instructors i ON i.user_id = u.user_id
WHERE u.role = 'INSTRUCTOR' AND u.is_deleted = FALSE AND i.user_id IS NULL

UNION ALL
SELECT 'multiple_pending_applications_per_user', COUNT(*)
FROM (
    SELECT user_id
    FROM instructor_applications
    WHERE status = 'PENDING'
    GROUP BY user_id
    HAVING COUNT(*) > 1
) t

UNION ALL
SELECT 'reviewed_application_missing_reviewer_or_time', COUNT(*)
FROM instructor_applications
WHERE status <> 'PENDING' AND (reviewed_by IS NULL OR reviewed_at IS NULL)

UNION ALL
SELECT 'sessions_remaining_capacity_mismatch', COUNT(*)
FROM sessions s
WHERE s.remaining_capacity < 0 OR s.remaining_capacity > s.capacity

UNION ALL
SELECT 'attended_booking_not_confirmed', COUNT(*)
FROM bookings
WHERE is_attended = TRUE AND status <> 'CONFIRMED'

UNION ALL
SELECT 'review_for_unattended_or_unconfirmed_booking', COUNT(*)
FROM reviews r
JOIN bookings b ON b.booking_id = r.booking_id
WHERE b.status <> 'CONFIRMED' OR b.is_attended = FALSE

UNION ALL
SELECT 'certificate_for_unattended_or_unconfirmed_booking', COUNT(*)
FROM certificates c
JOIN bookings b ON b.booking_id = c.booking_id
WHERE b.status <> 'CONFIRMED' OR b.is_attended = FALSE

UNION ALL
SELECT 'coupon_used_count_exceeds_limit', COUNT(*)
FROM coupons
WHERE used_count > usage_limit

UNION ALL
SELECT 'attendance_for_unconfirmed_booking', COUNT(*)
FROM meeting_attendance a
JOIN bookings b ON b.booking_id = a.booking_id
WHERE b.status <> 'CONFIRMED'

UNION ALL
SELECT 'attended_without_80_percent', COUNT(*)
FROM bookings b
JOIN (SELECT session_id, COUNT(*) AS lessons
      FROM session_meetings GROUP BY session_id) t ON t.session_id = b.session_id
LEFT JOIN (SELECT booking_id, COUNT(*) FILTER (WHERE is_present) AS came
           FROM meeting_attendance GROUP BY booking_id) p ON p.booking_id = b.booking_id
WHERE b.is_attended AND COALESCE(p.came, 0) < 0.8 * t.lessons

UNION ALL
SELECT 'payment_amount_differs_from_final_price', COUNT(*)
FROM payments p
JOIN bookings b ON b.booking_id = p.booking_id
WHERE p.amount <> b.final_price

UNION ALL
SELECT 'booking_live_and_archived', COUNT(*)
FROM bookings b
JOIN bookings_archive a USING (booking_id)

UNION ALL
SELECT 'session_live_and_archived', COUNT(*)
FROM sessions s
JOIN sessions_archive a USING (session_id)

UNION ALL
SELECT 'archived_booking_with_live_child', COUNT(*)
FROM bookings_archive a
WHERE EXISTS (SELECT 1 FROM payments p     WHERE p.booking_id = a.booking_id)
   OR EXISTS (SELECT 1 FROM reviews r      WHERE r.booking_id = a.booking_id)
   OR EXISTS (SELECT 1 FROM certificates c WHERE c.booking_id = a.booking_id);