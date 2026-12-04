-- crud/users.sql (Ömer Faruk Kaya) · C, R, U, D (soft delete) on users & instructor_applications
-- Run: docker exec -i fabersql-db psql -U fabersql_owner -d fabersql < db/crud/users.sql
BEGIN;

\echo '--- C: register a new regular user (FR-01)'
INSERT INTO users (full_name, email, password_hash, phone_number, role)
VALUES ('Test Kullanıcı', 'test.crud.user@example.com', '$2b$12$examplebcrypthashvalue000000000000000000000000000000000', '+905551112233', 'USER')
RETURNING user_id, full_name, email, role, is_banned, is_deleted \gset

\echo '--- R: list active users (excluding soft-deleted)'
SELECT user_id, full_name, email, role, is_banned, created_at
FROM users
WHERE is_deleted = FALSE
ORDER BY created_at DESC
LIMIT 5;

\echo '--- U: update user profile (FR-02)'
UPDATE users
SET full_name    = 'Test Kullanıcı Güncel',
    phone_number = '+905559998877'
WHERE user_id = :user_id
RETURNING user_id, full_name, phone_number;

\echo '--- C (application): user submits an instructor application (FR-03)'
INSERT INTO instructor_applications (user_id, background_info)
VALUES (:user_id, '5 years of woodworking and ceramic workshop experience.')
RETURNING application_id, user_id, status, submitted_at \gset

\echo '--- U (admin): admin approves or rejects application (FR-16)'
SELECT user_id AS admin_id FROM users WHERE role = 'ADMIN' AND NOT is_deleted ORDER BY user_id LIMIT 1 \gset
UPDATE instructor_applications
SET status      = 'REJECTED',
    reviewed_by = :admin_id,
    reviewed_at = NOW()
WHERE application_id = :application_id
RETURNING application_id, status, reviewed_by, reviewed_at;

\echo '--- U (admin): ban and unban user (FR-16)'
UPDATE users SET is_banned = TRUE  WHERE user_id = :user_id RETURNING user_id, is_banned;
UPDATE users SET is_banned = FALSE WHERE user_id = :user_id RETURNING user_id, is_banned;

\echo '--- D (soft delete): mark user as deleted without losing history (NFR-05)'
UPDATE users
SET is_deleted = TRUE
WHERE user_id = :user_id
RETURNING user_id, email, is_deleted;

\echo '--- C (re-register): deleted user email can be reused thanks to partial unique index'
INSERT INTO users (full_name, email, password_hash, role)
VALUES ('Yeni Hesap', 'test.crud.user@example.com', '$2b$12$examplebcrypthashvalue000000000000000000000000000000000', 'USER')
RETURNING user_id, full_name, email;

ROLLBACK;