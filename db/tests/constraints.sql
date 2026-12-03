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
