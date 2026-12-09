CREATE TABLE coupons (
    coupon_id      SERIAL        PRIMARY KEY,
    workshop_id    INTEGER       NOT NULL,
    code           VARCHAR(30)   NOT NULL,
    discount_type  VARCHAR(10)   NOT NULL,
    discount_value NUMERIC(10,2) NOT NULL,
    base_price     NUMERIC(10,2) NOT NULL,
    usage_limit    INTEGER       NOT NULL,
    used_count     INTEGER       NOT NULL DEFAULT 0,
    created_at     TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    valid_until    TIMESTAMPTZ   NOT NULL,
    CONSTRAINT fk_coupons_workshop   FOREIGN KEY (workshop_id) REFERENCES workshops (workshop_id) ON DELETE RESTRICT,
    CONSTRAINT uq_coupons_code       UNIQUE (code),
    CONSTRAINT chk_coupons_type      CHECK (discount_type IN ('PERCENT', 'FIXED')),
    CONSTRAINT chk_coupons_value     CHECK (discount_value > 0),
    CONSTRAINT chk_coupons_base_price CHECK (base_price >= 0),
    CONSTRAINT chk_coupons_fixed_max  CHECK (discount_type = 'PERCENT' OR discount_value <= base_price),
    CONSTRAINT chk_coupons_limit     CHECK (usage_limit >= 1),
    CONSTRAINT chk_coupons_used      CHECK (used_count BETWEEN 0 AND usage_limit),
    CONSTRAINT chk_coupons_percent   CHECK (discount_type = 'FIXED' OR discount_value <= 100),
    CONSTRAINT chk_coupons_valid_dates CHECK (valid_until > created_at)
);

CREATE INDEX idx_coupons_workshop ON coupons (workshop_id);