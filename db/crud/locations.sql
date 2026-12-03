-- crud/locations.sql (Muhammed Yusuf) · full C, R, U, D on locations
-- Everything runs inside BEGIN ... ROLLBACK, so the script can be run again and again.
-- Run: docker exec -i fabersql-db psql -U fabersql_owner -d fabersql < db/crud/locations.sql
BEGIN;

\echo '--- C: a new venue'
INSERT INTO locations (venue_name, city, district, address)
VALUES ('Moda Seramik Atölyesi', 'Istanbul', 'Kadıköy', 'Moda Cd. No:42')
RETURNING location_id \gset
SELECT * FROM locations WHERE location_id = :location_id;

\echo '--- R: venues of one city with how many sessions each one hosts'
SELECT l.location_id, l.venue_name, l.district, COUNT(s.session_id) AS sessions
FROM locations l
LEFT JOIN sessions s ON s.location_id = l.location_id
WHERE l.city = 'Istanbul'
GROUP BY l.location_id
ORDER BY sessions DESC, l.venue_name;

\echo '--- U: the venue moves to a new address'
UPDATE locations
SET address = 'Bahariye Cd. No:7'
WHERE location_id = :location_id
RETURNING location_id, venue_name, address;

\echo '--- D: a venue without sessions can be deleted'
DELETE FROM locations WHERE location_id = :location_id RETURNING location_id;

\echo '--- D (rejected): a venue that hosts sessions cannot be deleted (ON DELETE RESTRICT)'
SELECT location_id AS busy_id FROM sessions ORDER BY session_id LIMIT 1 \gset
SAVEPOINT before_delete;
DELETE FROM locations WHERE location_id = :busy_id;
ROLLBACK TO SAVEPOINT before_delete;

ROLLBACK;
