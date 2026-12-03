-- crud/instructors.sql (Muhammed Yusuf) · C, R, U, D on instructors
-- In the app an instructors row is created when an admin approves an application (Ömer's flow);
-- here the same INSERT is shown on its own.
-- Run: docker exec -i fabersql-db psql -U fabersql_owner -d fabersql < db/crud/instructors.sql
BEGIN;

SELECT u.user_id AS uid
FROM users u
WHERE u.role = 'USER' AND NOT u.is_banned AND NOT u.is_deleted
  AND NOT EXISTS (SELECT 1 FROM instructors i WHERE i.user_id = u.user_id)
ORDER BY u.user_id LIMIT 1 \gset

\echo '--- C: a regular user becomes an instructor (user_id is both PK and FK)'
UPDATE users SET role = 'INSTRUCTOR' WHERE user_id = :uid;
INSERT INTO instructors (user_id, bio, expertise, qualifications)
VALUES (:uid, 'Ceramic artist teaching hand-building and wheel throwing.', 'Pottery', NULL)
RETURNING user_id, expertise, approved_at;

\echo '--- R: instructor list with name and number of active workshops'
SELECT i.user_id, u.full_name, i.expertise, COUNT(w.workshop_id) AS workshops
FROM instructors i
JOIN users u ON u.user_id = i.user_id
LEFT JOIN workshops w ON w.instructor_id = i.user_id AND NOT w.is_deleted
WHERE NOT u.is_deleted AND NOT u.is_banned
GROUP BY i.user_id, u.user_id
ORDER BY workshops DESC, u.full_name
LIMIT 5;

\echo '--- U: the instructor edits their public profile'
UPDATE instructors
SET bio            = 'Ceramic artist with 8 years of studio experience.',
    qualifications = 'Mimar Sinan Fine Arts University, Ceramics BA'
WHERE user_id = :uid
RETURNING user_id, bio, qualifications;

\echo '--- D: an instructor without workshops can be removed'
DELETE FROM instructors WHERE user_id = :uid RETURNING user_id;

\echo '--- D (rejected): an instructor who owns workshops cannot be removed (ON DELETE RESTRICT)'
SELECT instructor_id AS busy_id FROM workshops ORDER BY workshop_id LIMIT 1 \gset
SAVEPOINT before_delete;
DELETE FROM instructors WHERE user_id = :busy_id;
ROLLBACK TO SAVEPOINT before_delete;

ROLLBACK;
