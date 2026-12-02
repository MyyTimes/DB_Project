CREATE TABLE workshops (
    workshop_id      SERIAL        PRIMARY KEY,
    instructor_id    INTEGER       NOT NULL,
    category_id      INTEGER       NOT NULL,
    title            VARCHAR(150)  NOT NULL,
    description      TEXT          NOT NULL,
    price            NUMERIC(10,2) NOT NULL,
    duration_minutes INTEGER       NOT NULL,           
    is_deleted       BOOLEAN       NOT NULL DEFAULT FALSE,
    created_at       TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    CONSTRAINT fk_workshops_instructor FOREIGN KEY (instructor_id) REFERENCES instructors (user_id)     ON DELETE RESTRICT,
    CONSTRAINT fk_workshops_category   FOREIGN KEY (category_id)   REFERENCES categories (category_id) ON DELETE RESTRICT,
    CONSTRAINT chk_workshops_price     CHECK (price >= 0),
    CONSTRAINT chk_workshops_duration  CHECK (duration_minutes > 0)
);

CREATE INDEX idx_workshops_instructor ON workshops (instructor_id);
CREATE INDEX idx_workshops_category   ON workshops (category_id);
CREATE INDEX idx_workshops_price      ON workshops (price);