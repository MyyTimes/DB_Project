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

-- ===== workshops / workshop_media / coupons (Eren) =====

-- Rule: a percent discount cannot exceed 100
-- Expected: violates check constraint "chk_coupons_percent"
BEGIN;
INSERT INTO coupons (workshop_id, code, discount_type, discount_value, usage_limit, valid_until)
SELECT MIN(workshop_id), 'TEST150', 'PERCENT', 150, 10, NOW() + INTERVAL '1 day' FROM workshops;
ROLLBACK;

-- Rule: coupon codes are unique across the whole table
-- Expected: duplicate key value violates unique constraint "uq_coupons_code"
BEGIN;
INSERT INTO coupons (workshop_id, code, discount_type, discount_value, usage_limit, valid_until)
SELECT workshop_id, code, 'FIXED', 10, 10, NOW() + INTERVAL '1 day' FROM coupons LIMIT 1;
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