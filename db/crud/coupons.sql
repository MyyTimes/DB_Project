-- crud/coupons.sql (Eren) · full C, R, U, D on coupons
BEGIN;
SELECT workshop_id AS wid FROM workshops WHERE NOT is_deleted ORDER BY workshop_id LIMIT 1 \gset

\echo '--- C: a 15% coupon for 30 days'
INSERT INTO coupons (workshop_id, code, discount_type, discount_value, usage_limit, valid_until)
VALUES (:wid, 'DEMO15', 'PERCENT', 15, 20, NOW() + INTERVAL '30 days')
RETURNING coupon_id \gset

\echo '--- R: checkout lookup by code: valid, not expired, not used up, with the new price'
SELECT c.coupon_id, c.code, w.title, w.price,
       GREATEST(0, ROUND(w.price - CASE c.discount_type
                                     WHEN 'PERCENT' THEN w.price * c.discount_value / 100
                                     ELSE c.discount_value END, 2)) AS price_after
FROM coupons c JOIN workshops w ON w.workshop_id = c.workshop_id
WHERE c.code = 'DEMO15' AND c.valid_until > NOW() AND c.used_count < c.usage_limit;

\echo '--- U: raise the limit and extend it'
UPDATE coupons SET usage_limit = 30, valid_until = NOW() + INTERVAL '60 days'
WHERE coupon_id = :coupon_id
RETURNING coupon_id, usage_limit, valid_until;

\echo '--- D: an unused coupon can be deleted'
DELETE FROM coupons WHERE coupon_id = :coupon_id RETURNING coupon_id;

\echo '--- D: a coupon that bookings used cannot (FK, ON DELETE RESTRICT)'
SAVEPOINT before_fk;
DELETE FROM coupons WHERE coupon_id = (SELECT coupon_id FROM bookings WHERE coupon_id IS NOT NULL LIMIT 1);
ROLLBACK TO SAVEPOINT before_fk;

ROLLBACK;