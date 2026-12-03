CREATE TABLE payments(
    payment_id  SERIAL PRIMARY KEY,
    booking_id  INTEGER NOT NULL,
    amount      NUMERIC(10,2)   NOT NULL,
    currency    CHAR(3) NOT NULL DEFAULT 'TRY',
    payment_method  VARCHAR(20) NOT NULL,
    status  VARCHAR(20) NOT NULL,
    paid_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT fk_payments_booking FOREIGN KEY (booking_id) REFERENCES bookings(booking_id) ON DELETE RESTRICT,
    CONSTRAINT uq_payments_booking  UNIQUE(booking_id),
    CONSTRAINT chk_payments_amount  CHECK(amount>=0),
    CONSTRAINT chk_payments_method  CHECK(payment_method IN ('CREDIT_CARD','DEBIT_CARD','WALLET')),
    CONSTRAINT chk_payments_status  CHECK(status IN ('APPROVED','REJECTED', 'REFUNDED'))
);