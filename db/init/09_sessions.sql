-- Table 6: sessions
-- Owner: Muhammed Yusuf Yıldız
-- A bookable group of a workshop (e.g. a Tue–Thu group and a Mon–Wed group of the same course).
-- Depends on: workshops (07), locations (06).

CREATE TABLE sessions (
    session_id          SERIAL       NOT NULL,
    workshop_id         INTEGER      NOT NULL,
    location_id         INTEGER      NOT NULL,
    group_name          VARCHAR(50)  NOT NULL,
    capacity            INTEGER      NOT NULL,
    remaining_capacity  INTEGER      NOT NULL,

    CONSTRAINT pk_sessions PRIMARY KEY (session_id),
    CONSTRAINT fk_sessions_workshop FOREIGN KEY (workshop_id)
        REFERENCES workshops (workshop_id)
        ON DELETE RESTRICT,
    CONSTRAINT fk_sessions_location FOREIGN KEY (location_id)
        REFERENCES locations (location_id)
        ON DELETE RESTRICT,
    CONSTRAINT ck_sessions_capacity  CHECK (capacity >= 1),
    CONSTRAINT ck_sessions_remaining CHECK (remaining_capacity BETWEEN 0 AND capacity)
);

CREATE INDEX idx_sessions_workshop ON sessions (workshop_id);
CREATE INDEX idx_sessions_location ON sessions (location_id);
