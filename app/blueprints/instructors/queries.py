"""Raw SQL for the instructors table and the Q-02 instructor dashboard (owner: Muhammed Yusuf Yıldız).

Instructor rows are created by the admin's application approval (Ömer's flow);
this blueprint reads, updates and (admin only) removes them.
"""

# ---------- Read ----------

LIST_INSTRUCTORS = """
    SELECT i.user_id, u.full_name, i.expertise, i.approved_at,
           COUNT(w.workshop_id) AS workshop_count
    FROM instructors i
    JOIN users u ON u.user_id = i.user_id
    LEFT JOIN workshops w ON w.instructor_id = i.user_id AND w.is_deleted = FALSE
    WHERE u.is_deleted = FALSE AND u.is_banned = FALSE
    GROUP BY i.user_id, u.user_id
    ORDER BY u.full_name
"""

GET_INSTRUCTOR = """
    SELECT i.user_id, i.bio, i.expertise, i.qualifications, i.approved_at,
           u.full_name, u.email
    FROM instructors i
    JOIN users u ON u.user_id = i.user_id
    WHERE i.user_id = %s AND u.is_deleted = FALSE
"""

# The instructor's workshops with the next upcoming lesson (nested subquery per workshop).
LIST_INSTRUCTOR_WORKSHOPS = """
    SELECT w.workshop_id, w.title, w.price, w.duration_minutes,
           (SELECT MIN(m.start_time)
            FROM sessions s
            JOIN session_meetings m ON m.session_id = s.session_id
            WHERE s.workshop_id = w.workshop_id
              AND m.start_time > NOW()) AT TIME ZONE 'Europe/Istanbul' AS next_lesson_local
    FROM workshops w
    WHERE w.instructor_id = %s AND w.is_deleted = FALSE
    ORDER BY w.title
"""

# ---------- Update ----------

UPDATE_INSTRUCTOR = """
    UPDATE instructors
    SET bio            = %(bio)s,
        expertise      = %(expertise)s,
        qualifications = %(qualifications)s
    WHERE user_id = %(user_id)s
"""

# ---------- Q-02: instructor dashboard ----------
# One row per workshop of the instructor: earnings, confirmed bookings, occupancy and rating.
# my_sessions picks the instructor's groups whose first lesson falls in the chosen period
# (Turkey dates, both ends inclusive; an empty end means "no limit"). Every measure is then
# aggregated over my_sessions in its own CTE and joined on workshop_id afterwards. Joining
# bookings, payments and reviews in one query would multiply rows (join fan-out) and inflate SUMs.
INSTRUCTOR_DASHBOARD = """
    WITH my_workshops AS (
        SELECT workshop_id, title, price
        FROM workshops
        WHERE instructor_id = %(instructor_id)s AND is_deleted = FALSE
    ),
    my_sessions AS (
        SELECT s.session_id, s.workshop_id, s.capacity, s.remaining_capacity
        FROM sessions s
        JOIN my_workshops w ON w.workshop_id = s.workshop_id
        LEFT JOIN LATERAL (
            SELECT MIN(m.start_time) AS first_start
            FROM session_meetings m
            WHERE m.session_id = s.session_id
        ) fm ON TRUE
        WHERE (%(date_from)s::date IS NULL
               OR fm.first_start >= %(date_from)s::date::timestamp AT TIME ZONE 'Europe/Istanbul')
          AND (%(date_to)s::date IS NULL
               OR fm.first_start <  (%(date_to)s::date + 1)::timestamp AT TIME ZONE 'Europe/Istanbul')
    ),
    seat_stats AS (
        SELECT workshop_id,
               COUNT(*)                            AS session_count,
               SUM(capacity)                       AS total_seats,
               SUM(capacity - remaining_capacity)  AS taken_seats
        FROM my_sessions
        GROUP BY workshop_id
    ),
    booking_stats AS (
        SELECT s.workshop_id, COUNT(*) AS confirmed_bookings
        FROM my_sessions s
        JOIN bookings b ON b.session_id = s.session_id
        WHERE b.status = 'CONFIRMED'
        GROUP BY s.workshop_id
    ),
    earnings AS (
        SELECT s.workshop_id, SUM(p.amount) AS earned
        FROM my_sessions s
        JOIN bookings b ON b.session_id = s.session_id
        JOIN payments p ON p.booking_id = b.booking_id
        WHERE p.status = 'APPROVED'
        GROUP BY s.workshop_id
    ),
    ratings AS (
        SELECT s.workshop_id,
               ROUND(AVG(r.rating), 2) AS avg_rating,
               COUNT(*)                AS review_count
        FROM my_sessions s
        JOIN bookings b ON b.session_id = s.session_id
        JOIN reviews r  ON r.booking_id = b.booking_id
        GROUP BY s.workshop_id
    )
    SELECT w.workshop_id, w.title, w.price,
           COALESCE(ss.session_count, 0)      AS session_count,
           COALESCE(bs.confirmed_bookings, 0) AS confirmed_bookings,
           COALESCE(e.earned, 0)              AS earned,
           COALESCE(ss.taken_seats, 0)        AS taken_seats,
           COALESCE(ss.total_seats, 0)        AS total_seats,
           CASE WHEN ss.total_seats > 0
                THEN ROUND(100.0 * ss.taken_seats / ss.total_seats, 1)
           END                                AS occupancy_pct,
           r.avg_rating,
           COALESCE(r.review_count, 0)        AS review_count
    FROM my_workshops w
    LEFT JOIN seat_stats    ss ON ss.workshop_id = w.workshop_id
    LEFT JOIN booking_stats bs ON bs.workshop_id = w.workshop_id
    LEFT JOIN earnings      e  ON e.workshop_id  = w.workshop_id
    LEFT JOIN ratings       r  ON r.workshop_id  = w.workshop_id
    ORDER BY earned DESC, w.title
"""


# ---------- Delete (admin) ----------
# The instructor role is taken back: the specialization row goes and the user is a USER again.
# workshops.instructor_id is ON DELETE RESTRICT, so an instructor who owns any workshop
# (even a soft-deleted one, which keeps its booking history) cannot be removed.

DELETE_INSTRUCTOR = "DELETE FROM instructors WHERE user_id = %s"

DEMOTE_USER = """
    UPDATE users SET role = 'USER'
    WHERE user_id = %s AND role = 'INSTRUCTOR'
"""
