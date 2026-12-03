--Next user on a waitlist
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