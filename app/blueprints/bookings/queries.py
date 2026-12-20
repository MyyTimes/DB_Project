"""Raw SQL for bookings, payments, attendance and certificates (Eren Kadir Çevik) """

_SESSION = """
    SELECT s.session_id, s.group_name, s.capacity, s.remaining_capacity,
           w.workshop_id, w.title, w.price, w.instructor_id,
           (SELECT MIN(m.start_time) FROM session_meetings m
             WHERE m.session_id = s.session_id) AS first_start,
           COALESCE((SELECT MIN(m.start_time) FROM session_meetings m
                      WHERE m.session_id = s.session_id) > NOW(), FALSE) AS is_open
    FROM sessions s
    JOIN workshops w  ON w.workshop_id = s.workshop_id
    JOIN categories c ON c.category_id = w.category_id
    WHERE s.session_id = %s AND NOT w.is_deleted AND NOT c.is_deleted
"""
SESSION_INFO = _SESSION
LOCK_SESSION = _SESSION + " FOR UPDATE OF s"
LOCK_SESSION_ROW = "SELECT 1 FROM sessions WHERE session_id = %s FOR UPDATE"

USER_CAN_BOOK = "SELECT 1 FROM users WHERE user_id = %s AND NOT is_banned AND NOT is_deleted"

# M2 Section 8: a seat held for a NOTIFIED user expires after 24 hours
EXPIRE_HELD = """
    UPDATE waitlist_entries SET status = 'EXPIRED'
    WHERE session_id = %s AND status = 'NOTIFIED'
      AND notified_at < NOW() - INTERVAL '24 hours'
    RETURNING waitlist_id
"""
TAKE_HELD_SEAT = """
    DELETE FROM waitlist_entries
    WHERE session_id = %s AND user_id = %s AND status = 'NOTIFIED'
    RETURNING waitlist_id
"""
# conditional UPDATE: no row back = the group is full (two people can never get the last seat)
TAKE_FREE_SEAT = """
    UPDATE sessions SET remaining_capacity = remaining_capacity - 1
    WHERE session_id = %s AND remaining_capacity > 0
    RETURNING remaining_capacity
"""
FREE_SEAT = "UPDATE sessions SET remaining_capacity = remaining_capacity + 1 WHERE session_id = %s"

INSERT_BOOKING = """
    INSERT INTO bookings (user_id, session_id, coupon_id, list_price, final_price)
    VALUES (%(user_id)s, %(session_id)s, %(coupon_id)s, %(list_price)s, %(final_price)s)
    RETURNING booking_id
"""
INSERT_PAYMENT = """
    INSERT INTO payments (booking_id, amount, payment_method, status)
    VALUES (%s, %s, %s, %s)
    RETURNING payment_id
"""
SET_BOOKING_STATUS = "UPDATE bookings SET status = %s WHERE booking_id = %s"

# lock_and_apply_coupon (PR #36) already added 1; a rejected payment gives the use back
COUPON_RETURN = "UPDATE coupons SET used_count = used_count - 1 WHERE coupon_id = %s"

MY_BOOKINGS = """
    SELECT b.booking_id, b.status, b.list_price, b.final_price, b.booked_at, b.is_attended,
           s.session_id, s.group_name, w.workshop_id, w.title,
           MIN(m.start_time) AS first_start, MAX(m.end_time) AS last_end,
           p.status AS payment_status, c.certificate_code,
           (b.status <> 'CANCELLED' AND NOT b.is_attended AND MIN(m.start_time) > NOW()) AS can_cancel,
           -- rejected payment: offer a new booking while the group has not started, has a free seat
           -- and the user has no other active booking in it
           (p.status = 'REJECTED' AND MIN(m.start_time) > NOW() AND s.remaining_capacity > 0
            AND NOT EXISTS (SELECT 1 FROM bookings b2
                            WHERE b2.user_id = b.user_id AND b2.session_id = b.session_id
                              AND b2.status <> 'CANCELLED')) AS can_retry
    FROM bookings b
    JOIN sessions s          ON s.session_id  = b.session_id
    JOIN workshops w         ON w.workshop_id = s.workshop_id
    JOIN session_meetings m  ON m.session_id  = s.session_id
    LEFT JOIN payments p     ON p.booking_id  = b.booking_id
    LEFT JOIN certificates c ON c.booking_id  = b.booking_id
    WHERE b.user_id = %s
    GROUP BY b.booking_id, s.session_id, w.workshop_id, p.payment_id, c.certificate_id
    ORDER BY first_start DESC
"""
LOCK_BOOKING = """
    SELECT b.booking_id, b.session_id, b.status, b.is_attended,
           COALESCE((SELECT MIN(m.start_time) FROM session_meetings m
                      WHERE m.session_id = b.session_id) > NOW(), FALSE) AS is_open
    FROM bookings b
    WHERE b.booking_id = %s AND b.user_id = %s
    FOR UPDATE
"""
REFUND = """
    UPDATE payments SET status = 'REFUNDED'
    WHERE booking_id = %s AND status = 'APPROVED'
    RETURNING payment_id
"""

# ---------------------------------------------------------------- attendance and certificates (FR-14)
SESSION_HEAD = """
    SELECT s.session_id, s.group_name, w.title, w.instructor_id,
           (SELECT MAX(end_time) FROM session_meetings m WHERE m.session_id = s.session_id) < NOW() AS finished
    FROM sessions s JOIN workshops w ON w.workshop_id = s.workshop_id
    WHERE s.session_id = %s
"""
MEETINGS = """
    SELECT meeting_id, start_time, end_time, start_time <= NOW() AS started
    FROM session_meetings WHERE session_id = %s ORDER BY start_time
"""
ATTENDANCE_SHEET = """
    SELECT b.booking_id, u.full_name, a.is_present, b.is_attended
    FROM bookings b
    JOIN users u ON u.user_id = b.user_id
    LEFT JOIN meeting_attendance a ON a.booking_id = b.booking_id AND a.meeting_id = %(meeting_id)s
    WHERE b.session_id = %(session_id)s AND b.status = 'CONFIRMED'
    ORDER BY u.full_name
"""
# the composite FK rejects a lesson of another group; the EXISTS rejects a lesson that has not started
UPSERT_ATTENDANCE = """
    INSERT INTO meeting_attendance (booking_id, meeting_id, session_id, is_present, marked_by)
    SELECT b.booking_id, %(meeting_id)s, b.session_id, %(is_present)s, %(marked_by)s
    FROM bookings b
    WHERE b.booking_id = %(booking_id)s AND b.session_id = %(session_id)s AND b.status = 'CONFIRMED'
      AND NOT b.is_attended     -- attendance is final once the certificate basis is set
      AND EXISTS (SELECT 1 FROM session_meetings m
                  WHERE m.meeting_id = %(meeting_id)s AND m.start_time <= NOW())
    ON CONFLICT (booking_id, meeting_id)
    DO UPDATE SET is_present = EXCLUDED.is_present, marked_by = EXCLUDED.marked_by, marked_at = NOW()
"""
ATTENDANCE_SUMMARY = """
    SELECT b.booking_id, u.full_name, t.lessons,
           COUNT(a.booking_id) FILTER (WHERE a.is_present) AS came,
           ROUND(100.0 * COUNT(a.booking_id) FILTER (WHERE a.is_present) / NULLIF(t.lessons, 0)) AS pct,
           c.certificate_code
    FROM bookings b
    JOIN users u ON u.user_id = b.user_id
    CROSS JOIN (SELECT COUNT(*) AS lessons FROM session_meetings WHERE session_id = %(sid)s) t
    LEFT JOIN meeting_attendance a ON a.booking_id = b.booking_id
    LEFT JOIN certificates c       ON c.booking_id = b.booking_id
    WHERE b.session_id = %(sid)s AND b.status = 'CONFIRMED'
    GROUP BY b.booking_id, u.full_name, t.lessons, c.certificate_code
    ORDER BY u.full_name
"""
# is_attended only ever goes FALSE -> TRUE, so an issued certificate never loses its basis
REFRESH_ATTENDED = """
    UPDATE bookings b SET is_attended = TRUE
    FROM (SELECT COUNT(*) AS lessons, MAX(end_time) AS ended
          FROM session_meetings WHERE session_id = %(sid)s) t,
         (SELECT booking_id, COUNT(*) FILTER (WHERE is_present) AS came
          FROM meeting_attendance WHERE session_id = %(sid)s
          GROUP BY booking_id) p
    WHERE b.booking_id = p.booking_id
      AND b.status = 'CONFIRMED' AND NOT b.is_attended
      AND t.ended < NOW() AND p.came >= 0.8 * t.lessons
"""
ISSUE_CERTIFICATES = """
    INSERT INTO certificates (booking_id, certificate_code)
    SELECT b.booking_id, UPPER(SUBSTR(MD5(b.booking_id::text || clock_timestamp()::text), 1, 12))
    FROM bookings b
    WHERE b.session_id = %(sid)s AND b.status = 'CONFIRMED' AND b.is_attended
      AND NOT EXISTS (SELECT 1 FROM certificates c WHERE c.booking_id = b.booking_id)
    RETURNING booking_id, certificate_code
"""


# Q-03 Part A: one row per finished group; "reached" is counted from meeting_attendance (>= 80 % present)
GROUP_SUMMARY = """
    WITH finished AS (
        SELECT s.session_id, w.title, s.group_name, u.full_name AS instructor_name,
               COUNT(m.meeting_id) AS lessons,
               MAX(m.end_time) AT TIME ZONE 'Europe/Istanbul' AS ended_local
        FROM sessions s
        JOIN workshops w        ON w.workshop_id = s.workshop_id
        JOIN users u            ON u.user_id     = w.instructor_id
        JOIN session_meetings m ON m.session_id  = s.session_id
        WHERE (%(iid)s::int IS NULL OR w.instructor_id = %(iid)s)
        GROUP BY s.session_id, w.title, s.group_name, u.full_name
        HAVING MAX(m.end_time) < NOW()
    ),
    per_booking AS (
        SELECT b.booking_id, b.session_id,
               COUNT(a.meeting_id) FILTER (WHERE a.is_present) AS came
        FROM bookings b
        JOIN finished f                ON f.session_id = b.session_id
        LEFT JOIN meeting_attendance a ON a.booking_id = b.booking_id
        WHERE b.status = 'CONFIRMED'
        GROUP BY b.booking_id, b.session_id
    )
    SELECT f.session_id, f.title, f.group_name, f.instructor_name, f.lessons, f.ended_local,
           COUNT(p.booking_id)                                          AS confirmed,
           COUNT(p.booking_id) FILTER (WHERE p.came >= 0.8 * f.lessons) AS reached,
           COUNT(c.certificate_id)                                      AS certified
    FROM finished f
    LEFT JOIN per_booking p  ON p.session_id = f.session_id
    LEFT JOIN certificates c ON c.booking_id = p.booking_id
    GROUP BY f.session_id, f.title, f.group_name, f.instructor_name, f.lessons, f.ended_local
    ORDER BY COUNT(p.booking_id) FILTER (WHERE p.came >= 0.8 * f.lessons) - COUNT(c.certificate_id) DESC,
             f.ended_local DESC
"""

# Q-03 Part B: participants who reached 80 % of a finished group but have no certificate yet (anti-join)
WAITING_CERTIFICATES = """
    WITH lessons AS (
        SELECT session_id, COUNT(*) AS lessons
        FROM session_meetings
        GROUP BY session_id
        HAVING MAX(end_time) < NOW()
    )
    SELECT s.session_id, w.title, s.group_name, u.full_name,
           COUNT(*) FILTER (WHERE a.is_present) AS came, l.lessons
    FROM bookings b
    JOIN lessons l            ON l.session_id  = b.session_id
    JOIN sessions s           ON s.session_id  = b.session_id
    JOIN workshops w          ON w.workshop_id = s.workshop_id
    JOIN users u              ON u.user_id     = b.user_id
    JOIN meeting_attendance a ON a.booking_id  = b.booking_id
    LEFT JOIN certificates c  ON c.booking_id  = b.booking_id
    WHERE (%(iid)s::int IS NULL OR w.instructor_id = %(iid)s)
      AND b.status = 'CONFIRMED'
      AND c.certificate_id IS NULL
    GROUP BY b.booking_id, s.session_id, w.title, s.group_name, u.full_name, l.lessons
    HAVING COUNT(*) FILTER (WHERE a.is_present) >= 0.8 * l.lessons
    ORDER BY s.session_id, u.full_name
"""

# Q-07 Part A: participants of this finished group who came at least once but missed the 80 % rule
NEAR_MISSES="""
    WITH lessons AS (
        SELECT COUNT(*) AS total_lessons, MAX(end_time) AS ended
        FROM session_meetings WHERE session_id = %(sid)s
    )
    SELECT u.full_name,
        COUNT(*) FILTER (WHERE a.is_present) AS came,
        l.total_lessons,
        ROUND(100.0 * COUNT(*) FILTER (WHERE a.is_present) 
            / NULLIF(l.total_lessons, 0),1) AS atd_pct,
        CEIL(0.8*l.total_lessons) - COUNT(*) FILTER (WHERE a.is_present) AS lessons_short
    FROM bookings b
    CROSS JOIN lessons l
    JOIN users u ON u.user_id=b.user_id
    JOIN meeting_attendance a ON a.booking_id=b.booking_id
    WHERE b.session_id = %(sid)s AND b.status='CONFIRMED' AND l.ended < NOW()
    GROUP BY b.booking_id, u.full_name, l. total_lessons
    HAVING COUNT(*) FILTER (WHERE a.is_present)<0.8*l.total_lessons
        AND COUNT(*) FILTER (WHERE a.is_present)>0
    ORDER BY lessons_short, u.full_name
"""

# Q-07 Part B: runs of 3 or more missed lessons in a row (gaps and islands)
ABSENCE_RUNS = """
    WITH lesson_no AS(
        SELECT meeting_id,
            ROW_NUMBER() OVER (ORDER BY start_time) AS lesson_no,
            COUNT(*) OVER ()    AS lessons
        FROM session_meetings WHERE session_id =%(sid)s
    ),
    marks AS(
        SELECT b.booking_id, b.user_id, n.lesson_no, n.lessons, a.is_present,
            LAG(a.is_present) OVER (PARTITION BY b.booking_id ORDER BY n.lesson_no) AS prev_present
        FROM bookings b
        JOIN meeting_attendance a ON a.booking_id=b.booking_id
        JOIN lesson_no n ON n.meeting_id= a.meeting_id
        WHERE b.session_id = %(sid)s AND b.status = 'CONFIRMED'
    ),
    runs AS (
        SELECT *, SUM (CASE WHEN is_present = prev_present THEN 0 
                        ELSE 1 END)
            OVER(PARTITION BY booking_id ORDER BY lesson_no) AS run_no
        FROM marks
    ),
    absence_runs AS(
        SELECT booking_id, user_id, lessons,
            MIN(lesson_no) AS first_missed, MAX(lesson_no) AS last_missed,
                COUNT(*) AS missed_in_a_row
        FROM runs WHERE NOT is_present
        GROUP BY booking_id, user_id, lessons, run_no
        HAVING COUNT(*)>=3
    )
    SELECT u.full_name, r.missed_in_a_row, r.first_missed, r.last_missed, r.lessons,
        EXISTS (SELECT 1 FROM runs x
            WHERE x.booking_id=r.booking_id AND x.is_present
                AND x.lesson_no > r.last_missed) AS came_back
    FROM absence_runs r
    JOIN users u ON u.user_id=r.user_id
    ORDER BY r.missed_in_a_row DESC, came_back, u.full_name
"""

GROUP_HAS_ATTENDED = """
    SELECT EXISTS (SELECT 1 FROM bookings 
            WHERE session_id = %s AND is_attended) AS locked
"""

DELETE_LESSON_ATTENDANCE = """
    DELETE FROM meeting_attendance
    WHERE session_id = %(sid)s AND meeting_id = %(meeting_id)s
"""

# ------------------------------------------------------------ admin: booking and payment history
_ADMIN_FROM ="""
    FROM bookings b
    JOIN users u ON u.user_id=b.user_id
    JOIN sessions s ON s.session_id=b.session_id
    JOIN workshops w ON w.workshop_id=s.workshop_id
    LEFT JOIN coupons cp ON cp.coupon_id=b.coupon_id
    LEFT JOIN payments p ON p.booking_id=b.booking_id
    WHERE (%(status)s::text IS NULL OR b.status= %(status)s)
        AND (%(pay)s::text  IS NULL OR COALESCE(p.status, 'NONE')= %(pay)s)
        AND (%(method)s::text IS NULL OR p.payment_method = %(method)s)
        AND (%(date_from)s::date IS NULL OR
            b.booked_at >= %(date_from)s::date::timestamp AT TIME ZONE 'Europe/Istanbul')
        AND (%(date_to)s::date IS NULL OR
            b.booked_at < (%(date_to)s::date+1)::timestamp AT TIME ZONE 'Europe/Istanbul')
        AND (%(q)s::text IS NULL OR u.full_name ILIKE '%%' || %(q)s || '%%'
            OR u.email ILIKE '%%' || %(q)s || '%%' OR b.booking_id::text = %(q)s)
""" 

ADMIN_BOOKINGS = """
    SELECT b.booking_id, b.booked_at, b.status, b.list_price, b.final_price,
        u.full_name, u.email,
        s.session_id, s.group_name, w.workshop_id, w.title,
        cp.code AS coupon_code,
        p.amount, p.payment_method, p.status AS payment_status, p.paid_at
""" + _ADMIN_FROM + """
    ORDER BY b.booked_at DESC, b.booking_id DESC
    LIMIT %(limit)s OFFSET %(offset)s
"""

ADMIN_BOOKING_TOTALS = """
    SELECT  COUNT(*) AS bookings,
            COUNT(*) FILTER (WHERE b.status = 'CONFIRMED') AS confirmed,
            COUNT(*) FILTER (WHERE b.status = 'CANCELLED') AS cancelled,
            COUNT(*) FILTER (WHERE b.status = 'PENDING') AS pending,
            COUNT(*) FILTER (WHERE p.status = 'REJECTED') AS rejected,
            COALESCE(SUM(p.amount) FILTER (WHERE p.status = 'APPROVED'), 0) AS collected,
            COALESCE(SUM(p.amount) FILTER (WHERE p.status = 'REFUNDED'), 0) AS refunded,
            COALESCE(SUM(b.list_price - b.final_price)
                FILTER (WHERE p.status = 'APPROVED'), 0) AS discounts
""" + _ADMIN_FROM


