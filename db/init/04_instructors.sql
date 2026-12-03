-- Table 4: instructors
-- Owner: Muhammed Yusuf Yıldız
-- 1:1 specialization of users: user_id is both PK and FK.

CREATE TABLE instructors (
    user_id         INTEGER       NOT NULL,
    bio             TEXT          NOT NULL,
    expertise       VARCHAR(100)  NOT NULL,
    qualifications  TEXT,
    approved_at     TIMESTAMPTZ   NOT NULL DEFAULT NOW(),

    CONSTRAINT pk_instructors PRIMARY KEY (user_id),
    CONSTRAINT fk_instructors_user FOREIGN KEY (user_id)
        REFERENCES users (user_id)
        ON DELETE RESTRICT
);
