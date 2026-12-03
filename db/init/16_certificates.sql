CREATE TABLE certificates(
    certificate_id  SERIAL PRIMARY KEY,
    booking_id      INTEGER NOT NULL,
    certificate_code    VARCHAR(20) NOT NULL,
    certificate_url     VARCHAR(500),
    issued_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT fk_certificates_booking FOREIGN KEY(booking_id) REFERENCES bookings(booking_id) ON DELETE RESTRICT,
    CONSTRAINT uq_certificates_booking UNIQUE(booking_id),
    CONSTRAINT uq_certificates_code UNIQUE(certificate_code)
);