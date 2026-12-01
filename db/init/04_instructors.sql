-- Table 4: instructors
-- Owner: Muhammed Yusuf Yıldız
-- 1:1 specialization of users: user_id is both PK and FK, so a user has at most one instructor row.

CREATE TABLE instructors (
    user_id         INTEGER      PRIMARY KEY
                                 REFERENCES users (user_id) ON DELETE RESTRICT,
    bio             TEXT         NOT NULL,
    expertise       VARCHAR(100) NOT NULL,
    qualifications  TEXT,
    approved_at     TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
