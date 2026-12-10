-- Table 7: session_meetings
-- Owner: Muhammed Yusuf Yıldız
-- Every lesson date of a session (1 row for a one-day workshop, ~16 for a two-month Tue–Thu course).
-- Times are TIMESTAMPTZ and stored in UTC.

CREATE TABLE session_meetings (
    meeting_id  SERIAL       NOT NULL,
    session_id  INTEGER      NOT NULL,
    start_time  TIMESTAMPTZ  NOT NULL,
    end_time    TIMESTAMPTZ  NOT NULL,

    CONSTRAINT pk_session_meetings PRIMARY KEY (meeting_id),
    CONSTRAINT fk_session_meetings_session FOREIGN KEY (session_id)
        REFERENCES sessions (session_id)
        ON DELETE CASCADE,
    CONSTRAINT ck_session_meetings_time CHECK (end_time > start_time),
    -- also serves as the index for the session_id foreign key
    CONSTRAINT uq_session_meetings_start UNIQUE (session_id, start_time),
    -- target of the composite FK from meeting_attendance
    CONSTRAINT uq_session_meetings_id_session UNIQUE (meeting_id, session_id)
);

CREATE INDEX idx_session_meetings_start ON session_meetings (start_time);
