CREATE TABLE audit_logs (
    log_id        SERIAL PRIMARY KEY,
    actor_user_id INTEGER,
    table_name    VARCHAR(30) NOT NULL,
    record_id     INTEGER NOT NULL,
    old_status    VARCHAR(20),
    new_status    VARCHAR(20) NOT NULL,
    changed_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_audit_actor FOREIGN KEY (actor_user_id) REFERENCES users (user_id) ON DELETE RESTRICT,
    CONSTRAINT chk_audit_table CHECK (table_name IN ('bookings', 'payments'))
);

CREATE INDEX idx_audit_actor ON audit_logs (actor_user_id);
CREATE INDEX idx_audit_record ON audit_logs (table_name, record_id);
