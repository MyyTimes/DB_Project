CREATE TABLE bookings (
    booking_id  SERIAL          PRIMARY KEY,
    user_id     INTEGER         NOT NULL,
    session_id  INTEGER         NOT NULL,
    coupon_id   INTEGER,
    status      VARCHAR(20)     NOT NULL DEFAULT 'PENDING',
    final_price NUMERIC(10,2)   NOT NULL,
    is_attended BOOLEAN         NOT NULL DEFAULT FALSE,
    booked_at   TIMESTAMPTZ     NOT NULL DEFAULT NOW(),
    list_price  NUMERIC(10,2)   NOT NULL, --workshop price at the booking time

    CONSTRAINT fk_bookings_user     FOREIGN KEY(user_id)    REFERENCES users(user_id) ON DELETE RESTRICT,
    CONSTRAINT fk_bookings_session  FOREIGN KEY(session_id) REFERENCES sessions(session_id) ON DELETE RESTRICT,
    CONSTRAINT fk_bookings_coupon   FOREIGN KEY(coupon_id)  REFERENCES coupons(coupon_id) ON DELETE RESTRICT,
    CONSTRAINT chk_bookings_status  CHECK(status IN ('PENDING','CONFIRMED','CANCELLED')),
    CONSTRAINT chk_bookings_final_price    CHECK(final_price>=0),
    CONSTRAINT chk_bookings_attended    CHECK(is_attended=FALSE OR status='CONFIRMED'),
    CONSTRAINT chk_bookings_list_price    CHECK (list_price >= 0),
    CONSTRAINT chk_bookings_final_le_list CHECK (final_price <= list_price),
    -- target of the composite FK from meeting_attendance
    CONSTRAINT uq_bookings_id_session   UNIQUE (booking_id, session_id)


);

--Only one active booking so a person that it's payment cancelled
-- try it again later
CREATE UNIQUE INDEX uq_bookings_active_user_session
    ON bookings (user_id, session_id)
    WHERE status <>'CANCELLED';

CREATE INDEX idx_bookings_user ON bookings(user_id);
CREATE INDEX idx_bookings_session ON bookings(session_id);
CREATE INDEX idx_bookings_coupon ON bookings(coupon_id);