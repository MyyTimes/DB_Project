-- Table 6: sessions
-- Owner: Muhammed Yusuf Yıldız
-- A bookable group of a workshop (e.g. a Tue–Thu group and a Mon–Wed group of the same course).
-- Depends on: workshops (07), locations (06).

CREATE TABLE sessions (
    session_id          SERIAL      PRIMARY KEY,
    workshop_id         INTEGER     NOT NULL
                                    REFERENCES workshops (workshop_id) ON DELETE RESTRICT,
    location_id         INTEGER     NOT NULL
                                    REFERENCES locations (location_id) ON DELETE RESTRICT,
    group_name          VARCHAR(50) NOT NULL,
    capacity            INTEGER     NOT NULL,
    remaining_capacity  INTEGER     NOT NULL,
    CONSTRAINT ck_sessions_capacity  CHECK (capacity >= 1),
    CONSTRAINT ck_sessions_remaining CHECK (remaining_capacity BETWEEN 0 AND capacity)
);

CREATE INDEX idx_sessions_workshop ON sessions (workshop_id);
CREATE INDEX idx_sessions_location ON sessions (location_id);
