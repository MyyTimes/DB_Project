-- Q-11 · Seat check for upcoming groups (Muhammed Yusuf) · FR-06, FR-08, FR-10, NFR-04
-- Tables:    sessions, workshops, locations, session_meetings, bookings, waitlist_entries
-- Technique: LATERAL joins. For every group, three small subqueries run "per row" and can see
--            s.session_id: active bookings, waitlist counts and the first lesson. No other query
--            in the project uses LATERAL (Q-02 uses CTEs, Q-04 FILTER, Q-06/Q-09 window functions).
-- Why:       sessions.remaining_capacity is a stored (denormalised) counter so that search does not
--            have to count bookings every time. This query recounts it from the rows and shows both
--            side by side. drift must be 0 for every group; anything else means a booking or
--            cancellation forgot to update the counter.
--            Seat rule (M2 §8): seats_left = capacity - active bookings (PENDING, CONFIRMED)
--                                           - NOTIFIED waitlist entries (a seat held for them).
-- Status:    runs on seed data; used by GET /sessions/seats.
-- Run:       docker exec -i fabersql-db psql -U fabersql_owner -d fabersql < db/queries/q11_seat_check.sql

\set city ''
\set only_drift false

SELECT s.session_id,
       w.title,
       s.group_name,
       l.city,
       nm.first_start AT TIME ZONE 'Europe/Istanbul'            AS first_lesson,
       s.capacity,
       bk.active                                                AS active_bookings,
       wl.notified                                              AS held_for_waitlist,
       s.remaining_capacity                                     AS stored_left,
       s.capacity - bk.active - wl.notified                     AS counted_left,
       s.remaining_capacity - (s.capacity - bk.active - wl.notified) AS drift,
       wl.waiting                                               AS waiting,
       CASE WHEN s.remaining_capacity = 0 AND wl.waiting > 0 THEN 'FULL, WAITLIST'
            WHEN s.remaining_capacity = 0                    THEN 'FULL'
            WHEN s.remaining_capacity * 5 <= s.capacity      THEN 'LAST SEATS'
            ELSE 'OPEN' END                                     AS seat_state
FROM sessions s
JOIN workshops w ON w.workshop_id = s.workshop_id
JOIN locations l ON l.location_id = s.location_id
CROSS JOIN LATERAL (
    SELECT COUNT(*) AS active
    FROM bookings b
    WHERE b.session_id = s.session_id
      AND b.status IN ('PENDING', 'CONFIRMED')
) bk
CROSS JOIN LATERAL (
    SELECT COUNT(*) FILTER (WHERE e.status = 'WAITING')  AS waiting,
           COUNT(*) FILTER (WHERE e.status = 'NOTIFIED') AS notified
    FROM waitlist_entries e
    WHERE e.session_id = s.session_id
) wl
JOIN LATERAL (
    SELECT MIN(m.start_time) AS first_start
    FROM session_meetings m
    WHERE m.session_id = s.session_id
) nm ON nm.first_start > NOW()                   -- only groups that have not started yet
WHERE NOT w.is_deleted
  AND (NULLIF(:'city', '') IS NULL OR l.city = :'city')
  AND (:only_drift IS NOT TRUE
       OR s.remaining_capacity <> s.capacity - bk.active - wl.notified)
ORDER BY ABS(s.remaining_capacity - (s.capacity - bk.active - wl.notified)) DESC,
         s.remaining_capacity, nm.first_start;

\echo '--- Summary: how many upcoming groups, how many full, how many with a wrong counter'
SELECT COUNT(*)                                                  AS upcoming_groups,
       COUNT(*) FILTER (WHERE s.remaining_capacity = 0)          AS full_groups,
       COUNT(*) FILTER (WHERE s.remaining_capacity
                              <> s.capacity - bk.active - wl.notified) AS groups_with_drift
FROM sessions s
CROSS JOIN LATERAL (SELECT COUNT(*) AS active FROM bookings b
                    WHERE b.session_id = s.session_id AND b.status IN ('PENDING', 'CONFIRMED')) bk
CROSS JOIN LATERAL (SELECT COUNT(*) AS notified FROM waitlist_entries e
                    WHERE e.session_id = s.session_id AND e.status = 'NOTIFIED') wl
WHERE (SELECT MIN(start_time) FROM session_meetings m WHERE m.session_id = s.session_id) > NOW();
