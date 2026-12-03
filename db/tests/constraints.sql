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

