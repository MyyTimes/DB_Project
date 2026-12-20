"""Raw SQL queries for the auth blueprint (FR-01, FR-02, FR-03)."""

GET_USER_FOR_LOGIN = """
SELECT user_id, full_name, email, password_hash, role, is_banned
FROM users
WHERE LOWER(email) = LOWER(%s)
  AND is_deleted = FALSE;
"""

GET_USER_FOR_RESET = """
SELECT user_id, full_name, email, password_hash, is_banned
FROM users
WHERE user_id = %s
  AND is_deleted = FALSE;
"""

INSERT_USER = """
INSERT INTO users (full_name, email, password_hash, phone_number, role)
VALUES (%(full_name)s, %(email)s, %(password_hash)s, %(phone_number)s, 'USER')
RETURNING user_id, full_name, email, role;
"""

GET_PROFILE = """
SELECT user_id, full_name, email, phone_number, role,
       created_at AT TIME ZONE 'Europe/Istanbul' AS created_at
FROM users
WHERE user_id = %s
  AND is_deleted = FALSE;
"""

GET_PASSWORD_HASH = """
SELECT password_hash
FROM users
WHERE user_id = %s
  AND is_deleted = FALSE;
"""

UPDATE_PROFILE = """
UPDATE users
SET full_name    = %(full_name)s,
    email        = %(email)s,
    phone_number = %(phone_number)s
WHERE user_id = %(user_id)s
  AND is_deleted = FALSE
RETURNING user_id, full_name, email, phone_number;
"""

UPDATE_PASSWORD = """
UPDATE users
SET password_hash = %s
WHERE user_id = %s
  AND is_deleted = FALSE;
"""

LIST_USER_APPLICATIONS = """
SELECT application_id, background_info, status,
       submitted_at AT TIME ZONE 'Europe/Istanbul' AS submitted_at,
       reviewed_at AT TIME ZONE 'Europe/Istanbul' AS reviewed_at
FROM instructor_applications
WHERE user_id = %s
ORDER BY submitted_at DESC, application_id DESC;
"""

INSERT_INSTRUCTOR_APPLICATION = """
INSERT INTO instructor_applications (user_id, background_info)
VALUES (%s, %s)
RETURNING application_id, status, submitted_at;
"""

WITHDRAW_INSTRUCTOR_APPLICATION = """
DELETE FROM instructor_applications
WHERE application_id = %s
  AND user_id = %s
  AND status = 'PENDING'
RETURNING application_id;
"""
