CREATE TABLE users (
    user_id       SERIAL PRIMARY KEY,
    full_name     VARCHAR(100) NOT NULL,
    email         VARCHAR(255) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    phone_number  VARCHAR(20),
    role          VARCHAR(20) NOT NULL DEFAULT 'USER',
    is_banned     BOOLEAN NOT NULL DEFAULT FALSE,
    is_deleted    BOOLEAN NOT NULL DEFAULT FALSE,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_users_email CHECK (email LIKE '%_@_%._%'),
    CONSTRAINT chk_users_role CHECK (role IN ('USER', 'INSTRUCTOR', 'ADMIN'))
);

CREATE UNIQUE INDEX uq_users_active_email
ON users (LOWER(email))
WHERE is_deleted = FALSE;
