CREATE TABLE instructor_applications (
    application_id   SERIAL PRIMARY KEY,
    user_id          INTEGER NOT NULL,
    background_info  TEXT NOT NULL,
    status           VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    submitted_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    reviewed_by      INTEGER,
    reviewed_at      TIMESTAMPTZ,
    CONSTRAINT fk_applications_user FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT fk_applications_reviewer FOREIGN KEY (reviewed_by) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT chk_applications_status CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED')),
    CONSTRAINT chk_applications_reviewed CHECK (
        status = 'PENDING' OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)
    )
);

CREATE UNIQUE INDEX uq_applications_one_pending
ON instructor_applications (user_id)
WHERE status = 'PENDING';

CREATE INDEX idx_applications_user ON instructor_applications (user_id);
CREATE INDEX idx_applications_reviewer ON instructor_applications (reviewed_by);
