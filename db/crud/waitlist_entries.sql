--Eray Sezgin Sarıdağ
--Her şey BEGIN ... ROLLBACK içinde olduğu için bu kod tekrar tekrar çalıştırılabilir.

BEGIN;

\echo 'Setup: a full upcoming session and an active user who is not in it'
SELECT s.session_id AS sid
FROM sessions s
WHERE s.remaining_capacity = 0
  AND (SELECT MIN(m.start_time) FROM session_meetings m WHERE m.session_id = s.session_id) > NOW()
ORDER BY s.session_id
LIMIT 1 \gset

SELECT u.user_id AS uid
FROM users u
WHERE u.role = 'USER' AND NOT u.is_banned AND NOT u.is_deleted
  AND NOT EXISTS (SELECT 1 FROM bookings b
                  WHERE b.user_id = u.user_id AND b.session_id = :sid
                    AND b.status <> 'CANCELLED')
  AND NOT EXISTS (SELECT 1 FROM waitlist_entries w
                  WHERE w.user_id = u.user_id AND w.session_id = :sid
                    AND w.status IN ('WAITING', 'NOTIFIED'))
ORDER BY u.user_id
LIMIT 1 \gset

SELECT :sid AS session_id, :uid AS user_id;


\echo 'Create Example: join the waitlist (only while the session is full)'
INSERT INTO waitlist_entries (user_id, session_id)
SELECT :uid, s.session_id
FROM sessions s
WHERE s.session_id = :sid AND s.remaining_capacity = 0
RETURNING waitlist_id \gset


\echo 'Read Example: the queue of this session with positions'
SELECT ROW_NUMBER() OVER (ORDER BY w.joined_at, w.waitlist_id) AS position,
       w.waitlist_id, w.user_id, u.full_name, w.joined_at
FROM waitlist_entries w
JOIN users u ON u.user_id = w.user_id
WHERE w.session_id = :sid AND w.status = 'WAITING'
  AND NOT u.is_banned AND NOT u.is_deleted
ORDER BY position;


\echo 'Constraint Example: a second active entry for the same session is rejected'
SAVEPOINT before_duplicate;
INSERT INTO waitlist_entries (user_id, session_id) VALUES (:uid, :sid);
ROLLBACK TO SAVEPOINT before_duplicate;


\echo 'Update Example: WAITING -> NOTIFIED (a seat is held for the user)'
UPDATE waitlist_entries SET status = 'NOTIFIED', notified_at = NOW()
WHERE waitlist_id = :waitlist_id
RETURNING waitlist_id, status, notified_at;


\echo 'Update Example: NOTIFIED -> EXPIRED (the user did not answer in time)'
UPDATE waitlist_entries SET status = 'EXPIRED'
WHERE waitlist_id = :waitlist_id
RETURNING waitlist_id, status, notified_at;


\echo 'Create Example: after EXPIRED the same user can join again'
INSERT INTO waitlist_entries (user_id, session_id)
VALUES (:uid, :sid)
RETURNING waitlist_id AS new_waitlist_id \gset

SELECT waitlist_id, user_id, session_id, status
FROM waitlist_entries
WHERE user_id = :uid AND session_id = :sid
ORDER BY waitlist_id;


\echo 'Delete Example: leave the waitlist'
DELETE FROM waitlist_entries
WHERE waitlist_id = :new_waitlist_id
RETURNING waitlist_id, user_id, session_id, status;

ROLLBACK;