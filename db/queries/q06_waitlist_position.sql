-- Tables: waitlist_entries, users
-- Technique: window function ROW_NUMBER() OVER (PARTITION BY session_id ORDER BY joined_at, waitlist_id)
-- Ties: entries with the same joined_at are ordered by waitlist_id, which comes from a sequence and is never equal
-- Status: complete. Position 1 is the user to notify when a seat is freed.
SELECT w.session_id, 
       w.waitlist_id, 
       u.user_id, 
       u.full_name, 
       w.joined_at, 
       ROW_NUMBER() OVER (PARTITION BY w.session_id
                          ORDER BY w.joined_at, w.waitlist_id) AS position
FROM waitlist_entries w
JOIN users u ON u.user_id = w.user_id
WHERE w.status = 'WAITING'
    AND NOT u.is_banned
    AND NOT u.is_deleted
ORDER BY w.session_id, position;