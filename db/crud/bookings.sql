-- C: book a seat (PENDING) + simulated payment + audit row
-- R: a user's bookings with workshop, group and first meeting
-- U: PENDING -> CONFIRMED, then CONFIRMED -> CANCELLED with refund
-- D: none on purpose. Bookings are history: payments, reviews, certificates
--    and audit rows point at them (ON DELETE RESTRICT), so we cancel, never delete.

\echo '--- pick an active user and an upcoming session with a free seat that the user has not booked'
SELECT u.user_id AS uid, s.session_id AS sid
FROM users u 
JOIN sessions s ON s.remaining_capacity>0
JOIN workshops w ON w.workshop_id = s.workshop_id
WHERE u.role ='USER' AND NOT (u.is_banned OR u.is_deleted)
    AND w.instructor_id <> u.user_id
    AND (SELECT MIN(m.start_time) FROM session_meetings m WHERE m.session_id=s.session_id) > NOW()
    AND NOT EXISTS (SELECT 1 FROM bookings b
                    WHERE b.user_id=u.user_id AND b.session_id = s.session_id
                        AND b.status <> 'CANCELLED')
ORDER BY u.user_id, s.session_id
LIMIT 1 \gset


BEGIN;

\echo '--- C: take the seat and create a PENDING booking'
UPDATE sessions SET remaining_capacity = remaining_capacity - 1
WHERE session_id = :sid AND remaining_capacity > 0;

INSERT INTO bookings (user_id, session_id, list_price, final_price)
SELECT :uid, s.session_id, w.price, w.price     --(list_price, final_price)
                                                -- no coupon: final_price = list_price
FROM sessions s JOIN workshops w ON w.workshop_id = s.workshop_id
WHERE s.session_id = :sid
RETURNING booking_id \gset

INSERT INTO audit_logs (actor_user_id, table_name, record_id, old_status, new_status)
VALUES (:uid, 'bookings', :booking_id, NULL, 'PENDING');

\echo '--- C: simulated payment, approved'
INSERT INTO payments (booking_id, amount, payment_method, status)
SELECT booking_id, final_price, 'CREDIT_CARD', 'APPROVED'
FROM bookings WHERE booking_id = :booking_id
RETURNING payment_id, amount, status;

\echo '--- U: booking confirmed'
UPDATE bookings SET status = 'CONFIRMED'
WHERE booking_id = :booking_id
RETURNING booking_id, status, final_price;

\echo '--- R: all bookings of this user'
SELECT b.booking_id, w.title, s.group_name, b.status, b.final_price,
       MIN(m.start_time) AS first_meeting
FROM bookings b
JOIN sessions s         ON s.session_id  = b.session_id
JOIN workshops w        ON w.workshop_id = s.workshop_id
JOIN session_meetings m ON m.session_id  = s.session_id
WHERE b.user_id = :uid
GROUP BY b.booking_id, w.title, s.group_name, b.status, b.final_price
ORDER BY first_meeting DESC;

\echo '--- U: cancel, refund, give the seat back'
UPDATE bookings SET status = 'CANCELLED' WHERE booking_id = :booking_id;
UPDATE payments SET status = 'REFUNDED'  WHERE booking_id = :booking_id;
UPDATE sessions SET remaining_capacity = remaining_capacity + 1 WHERE session_id = :sid;
SELECT b.booking_id, b.status AS booking_status, p.status AS payment_status
FROM bookings b JOIN payments p ON p.booking_id = b.booking_id
WHERE b.booking_id = :booking_id;

ROLLBACK; 