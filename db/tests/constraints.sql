--Eray:
-- 1. Bu koddaki her test hata vermeli ve beklenen hatanın ismi her testten önce yazılmalı.
-- 2. Testlerin formatı şöyle olmalı: 
--    a. Rule: <the business rule in plain words>
--    b. Expected: <error text containing the constraint name>
-- 3. BEGIN ... ROLLBACK kullanımı veritabanının değişmemesini sağlar, kullanmayı unutma.
-- 4. Hepsini çalıştırmak için:
--    -- docker cp db fabersql-db:/tmp/db
--    -- docker exec -it fabersql-db psql -U fabersql_owner -d fabersql -f /tmp/db/tests/constraints.sql

\set ECHO queries

-- ===== categories / waitlist_entries / reviews (Eray) =====

-- Rule: Two main categories cannot share a name (NULL parents count as equal)
-- Expected: Duplicate key value violates unique constraint "uq_categories_parent_name"
BEGIN;
INSERT INTO categories (name) VALUES ('Cooking');
ROLLBACK;

-- Rule: A category cannot be its own parent
-- Expected: Violates check constraint "chk_categories_not_own_parent"
BEGIN;
UPDATE categories SET parent_id = category_id WHERE category_id = (SELECT MIN(category_id) FROM categories);
ROLLBACK;

-- Rule: A NOTIFIED entry must say when it was notified
-- Expected: Violates check constraint "chk_waitlist_notified"
BEGIN;
UPDATE waitlist_entries SET status = 'NOTIFIED' WHERE waitlist_id = (SELECT MIN(waitlist_id) FROM waitlist_entries);
ROLLBACK;

-- Rule: Rating is between 1 and 5
-- Expected: Violates check constraint "chk_reviews_rating"
BEGIN;
UPDATE reviews SET rating = 6 WHERE review_id = (SELECT MIN(review_id) FROM reviews);
ROLLBACK;

-- Rule: A booking can have only one review
-- Expected: Duplicate key value violates unique constraint "uq_reviews_booking"
BEGIN;
INSERT INTO reviews (booking_id, rating) SELECT booking_id, 5 FROM reviews LIMIT 1;
ROLLBACK;

-- Rule: A user can have only one active (WAITING or NOTIFIED) entry per session
-- Expected: Duplicate key value violates unique constraint "uq_waitlist_active"
BEGIN;
INSERT INTO waitlist_entries (user_id, session_id)
SELECT user_id, session_id FROM waitlist_entries WHERE status = 'WAITING' LIMIT 1;
ROLLBACK;

-- ===== workshops / workshop_media / coupons (Eren) =====

-- Rule: a percent discount cannot exceed 100
-- Expected: violates check constraint "chk_coupons_percent"
BEGIN;
INSERT INTO coupons (workshop_id, code, discount_type, discount_value, base_price, usage_limit, valid_until)
SELECT MIN(workshop_id), 'TEST150', 'PERCENT', 150, 1000.00, 10, NOW() + INTERVAL '1 day' FROM workshops;
ROLLBACK;

-- Rule: coupon codes are unique across the whole table
-- Expected: duplicate key value violates unique constraint "uq_coupons_code"
BEGIN;
INSERT INTO coupons (workshop_id, code, discount_type, discount_value, base_price, usage_limit, valid_until)
SELECT workshop_id, code, 'FIXED', 10, 1000.00, 10, NOW() + INTERVAL '1 day' FROM coupons LIMIT 1;
ROLLBACK;

-- Rule: a coupon cannot be used more than its limit
-- Expected: violates check constraint "chk_coupons_used"
BEGIN;
UPDATE coupons SET used_count = usage_limit + 1 WHERE coupon_id = (SELECT MIN(coupon_id) FROM coupons);
ROLLBACK;

-- Rule: price can't be negative
-- Expected: violates check constraint "chk_workshops_price"
BEGIN;
UPDATE workshops SET price = -1 WHERE workshop_id = (SELECT MIN(workshop_id) FROM workshops);
ROLLBACK;

-- Rule: only one thumbnail per workshop
-- Expected: duplicate key value violates unique constraint "uq_media_one_thumbnail"
BEGIN;
INSERT INTO workshop_media (workshop_id, media_url, media_type, is_thumbnail)
SELECT workshop_id, 'https://example.com/x.jpg', 'IMAGE', TRUE
FROM workshop_media WHERE is_thumbnail LIMIT 1;
ROLLBACK;

-- Rule: the same media URL cannot be attached to a workshop twice (partial key of the weak entity)
-- Expected: duplicate key value violates unique constraint "uq_media_workshop_url"
BEGIN;
INSERT INTO workshop_media (workshop_id, media_url, media_type, is_thumbnail)
SELECT workshop_id, media_url, media_type, FALSE
FROM workshop_media WHERE NOT is_thumbnail LIMIT 1;
ROLLBACK;

-- ===== instructors / locations / sessions / session_meetings (Muhammed Yusuf) =====

-- Rule: A user can have only one instructor profile (user_id is the primary key)
-- Expected: Duplicate key value violates unique constraint "pk_instructors"
BEGIN;
INSERT INTO instructors (user_id, bio, expertise)
SELECT user_id, 'second profile', 'Pottery' FROM instructors ORDER BY user_id LIMIT 1;
ROLLBACK;

-- Rule: An instructor profile must belong to an existing user
-- Expected: Violates foreign key constraint "fk_instructors_user"
BEGIN;
INSERT INTO instructors (user_id, bio, expertise) VALUES (999999, 'ghost', 'Pottery');
ROLLBACK;

-- Rule: The same venue cannot be entered twice at the same address
-- Expected: Duplicate key value violates unique constraint "uq_locations_venue_address"
BEGIN;
INSERT INTO locations (venue_name, city, district, address)
SELECT venue_name, city, district, address FROM locations ORDER BY location_id LIMIT 1;
ROLLBACK;

-- Rule: A venue that hosts sessions cannot be deleted
-- Expected: Violates foreign key constraint "fk_sessions_location"
BEGIN;
DELETE FROM locations WHERE location_id = (SELECT location_id FROM sessions ORDER BY session_id LIMIT 1);
ROLLBACK;

-- Rule: A session has at least one seat
-- Expected: Violates check constraint "ck_sessions_capacity"
BEGIN;
UPDATE sessions SET capacity = 0, remaining_capacity = 0 WHERE session_id = (SELECT MIN(session_id) FROM sessions);
ROLLBACK;

-- Rule: Remaining seats are between 0 and the capacity (no overbooking)
-- Expected: Violates check constraint "ck_sessions_remaining"
BEGIN;
UPDATE sessions SET remaining_capacity = capacity + 1 WHERE session_id = (SELECT MIN(session_id) FROM sessions);
ROLLBACK;

-- Rule: A lesson ends after it starts
-- Expected: Violates check constraint "ck_session_meetings_time"
BEGIN;
UPDATE session_meetings SET end_time = start_time WHERE meeting_id = (SELECT MIN(meeting_id) FROM session_meetings);
ROLLBACK;

-- Rule: One session cannot have two lessons starting at the same time
-- Expected: Duplicate key value violates unique constraint "uq_session_meetings_start"
BEGIN;
INSERT INTO session_meetings (session_id, start_time, end_time)
SELECT session_id, start_time, end_time FROM session_meetings ORDER BY meeting_id LIMIT 1;
ROLLBACK;

-- ===== bookings / payments / certificates (Eren Kadir Çevik) =====

-- Rule: only a CONFIRMED booking can be attended
-- Expected: violates check constraint "chk_bookings_attended"
BEGIN;
INSERT INTO bookings (user_id, session_id, status, list_price, final_price, is_attended)
SELECT u.user_id, s.session_id, 'PENDING', 100, 100, TRUE
FROM users u CROSS JOIN sessions s
WHERE NOT EXISTS (SELECT 1 FROM bookings b
                  WHERE b.user_id = u.user_id AND b.session_id = s.session_id
                    AND b.status <> 'CANCELLED')
LIMIT 1;
ROLLBACK;

-- Rule: one active booking per user and session
-- Expected: duplicate key value violates unique constraint "uq_bookings_active_user_session"
BEGIN;
INSERT INTO bookings (user_id, session_id, list_price, final_price)
SELECT user_id, session_id, list_price, final_price FROM bookings
WHERE status <> 'CANCELLED' LIMIT 1;
ROLLBACK;

-- Rule: at most one payment per booking (1:1)
-- Expected: duplicate key value violates unique constraint "uq_payments_booking"
BEGIN;
INSERT INTO payments (booking_id, amount, payment_method, status)
SELECT booking_id, amount, 'WALLET', 'APPROVED' FROM payments LIMIT 1;
ROLLBACK;

-- Rule: payment method must be one of the allowed values
-- Expected: violates check constraint "chk_payments_method"
BEGIN;
INSERT INTO payments (booking_id, amount, payment_method, status)
SELECT b.booking_id, 10, 'CASH', 'APPROVED' FROM bookings b
WHERE NOT EXISTS (SELECT 1 FROM payments p WHERE p.booking_id = b.booking_id)
LIMIT 1;
ROLLBACK;

-- Rule: a certificate must belong to an existing booking
-- Expected: violates foreign key constraint "fk_certificates_booking"
BEGIN;
INSERT INTO certificates (booking_id, certificate_code) VALUES (999999, 'TESTCODE0001');
ROLLBACK;

-- Rule: the price paid cannot be higher than the list price at booking time
-- Expected: violates check constraint "chk_bookings_final_le_list"
BEGIN;
UPDATE bookings SET final_price = list_price + 1
WHERE booking_id = (SELECT MIN(booking_id) FROM bookings);
ROLLBACK;

-- Rule: attendance can only be taken for a lesson of the booking's own group
-- Expected: violates foreign key constraint "fk_attendance_meeting"
BEGIN;
INSERT INTO meeting_attendance (booking_id, meeting_id, session_id, is_present, marked_by)
SELECT b.booking_id, m.meeting_id, b.session_id, TRUE, b.user_id
FROM bookings b
JOIN session_meetings m ON m.session_id <> b.session_id
WHERE b.status = 'CONFIRMED'
LIMIT 1;
ROLLBACK;

-- Rule: one attendance row per booking and lesson
-- Expected: duplicate key value violates unique constraint "pk_meeting_attendance"
BEGIN;
INSERT INTO meeting_attendance (booking_id, meeting_id, session_id, is_present, marked_by)
SELECT booking_id, meeting_id, session_id, NOT is_present, marked_by
FROM meeting_attendance LIMIT 1;
ROLLBACK;

-- ===== users / instructor_applications / audit_logs (Ömer Faruk Kaya) =====

-- Rule: User email must have a valid local@domain.tld format
-- Expected: violates check constraint "chk_users_email"
BEGIN;
INSERT INTO users (full_name, email, password_hash)
VALUES ('Bad Email', 'not-an-email', '$2b$12$examplehash0000000000000000000000000000000000000000000');
ROLLBACK;

-- Rule: Two active (non-deleted) users cannot share the same email (case-insensitive)
-- Expected: duplicate key value violates unique constraint "uq_users_active_email"
BEGIN;
INSERT INTO users (full_name, email, password_hash)
SELECT 'Duplicate Active', UPPER(email), password_hash
FROM users WHERE is_deleted = FALSE ORDER BY user_id LIMIT 1;
ROLLBACK;

-- Rule: User role must be USER, INSTRUCTOR, or ADMIN
-- Expected: violates check constraint "chk_users_role"
BEGIN;
INSERT INTO users (full_name, email, password_hash, role)
VALUES ('Bad Role', 'bad.role@example.com', '$2b$12$examplehash0000000000000000000000000000000000000000000', 'SUPERADMIN');
ROLLBACK;

-- Rule: A user can have at most one PENDING instructor application at a time
-- Expected: duplicate key value violates unique constraint "uq_applications_one_pending"
BEGIN;
INSERT INTO instructor_applications (user_id, background_info, status)
SELECT user_id, 'Duplicate pending application attempt', 'PENDING'
FROM instructor_applications WHERE status = 'PENDING' ORDER BY application_id LIMIT 1;
ROLLBACK;

-- Rule: A reviewed (APPROVED / REJECTED) application must record reviewed_by and reviewed_at
-- Expected: violates check constraint "chk_applications_reviewed"
BEGIN;
UPDATE instructor_applications
SET status = 'APPROVED', reviewed_by = NULL, reviewed_at = NULL
WHERE application_id = (SELECT MIN(application_id) FROM instructor_applications WHERE status = 'PENDING');
ROLLBACK;

-- Rule: Audit logs only track bookings and payments status transitions
-- Expected: violates check constraint "chk_audit_table"
BEGIN;
INSERT INTO audit_logs (actor_user_id, table_name, record_id, old_status, new_status)
VALUES (NULL, 'users', 1, 'USER', 'ADMIN');
ROLLBACK;

-- Rule: Audit logs are append-only for the application role (NFR-10)
-- Expected: permission denied for table audit_logs
BEGIN;
SET LOCAL ROLE fabersql_app;
UPDATE audit_logs SET new_status = 'CANCELLED' WHERE log_id = (SELECT MIN(log_id) FROM audit_logs);
ROLLBACK;

-- ===== archiving, NFR-08 (Muhammed Yusuf) =====

-- Rule: Archiving is a maintenance job for the database owner; the web app cannot run it
-- Expected: permission denied for procedure archive_old_sessions
BEGIN;
SET LOCAL ROLE fabersql_app;
CALL archive_old_sessions(INTERVAL '6 months');
ROLLBACK;

-- Rule: The archive is a frozen history; the web app may read it but not change it
-- Expected: permission denied for table bookings_archive
BEGIN;
SET LOCAL ROLE fabersql_app;
DELETE FROM bookings_archive;
ROLLBACK;
