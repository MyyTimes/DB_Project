CREATE TABLE waitlist_entries (
    waitlist_id SERIAL PRIMARY KEY,
    user_id     INTEGER NOT NULL,
    session_id  INTEGER NOT NULL,
    joined_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    status      VARCHAR(20) NOT NULL DEFAULT 'WAITING',
    notified_at TIMESTAMPTZ,
    CONSTRAINT fk_waitlist_user FOREIGN KEY (user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT fk_waitlist_session FOREIGN KEY (session_id) REFERENCES sessions (session_id) ON DELETE CASCADE,
    CONSTRAINT chk_waitlist_status CHECK (status IN ('WAITING', 'NOTIFIED', 'EXPIRED')),
    CONSTRAINT chk_waitlist_notified CHECK (status <> 'NOTIFIED' OR notified_at IS NOT NULL)
);

CREATE UNIQUE INDEX uq_waitlist_active
    ON waitlist_entries (user_id, session_id)
    WHERE status IN ('WAITING', 'NOTIFIED');

CREATE INDEX idx_waitlist_user    ON waitlist_entries (user_id);
CREATE INDEX idx_waitlist_session ON waitlist_entries (session_id, joined_at);