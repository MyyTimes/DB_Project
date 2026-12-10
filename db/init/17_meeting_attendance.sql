-- Weak entity: identified by its owners' keys (booking_id, meeting_id).
-- Depends on: users (01), session_meetings (10), bookings (12).

CREATE TABLE meeting_attendance (
    booking_id  INTEGER      NOT NULL,
    meeting_id  INTEGER      NOT NULL,
    session_id  INTEGER      NOT NULL,
    is_present  BOOLEAN      NOT NULL,
    marked_by   INTEGER      NOT NULL,
    marked_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW(),

    CONSTRAINT pk_meeting_attendance PRIMARY KEY (booking_id, meeting_id),
    CONSTRAINT fk_attendance_booking FOREIGN KEY (booking_id, session_id)   REFERENCES bookings (booking_id, session_id) ON DELETE RESTRICT,
    CONSTRAINT fk_attendance_meeting FOREIGN KEY (meeting_id, session_id)   REFERENCES session_meetings (meeting_id, session_id) ON DELETE CASCADE,
    CONSTRAINT fk_attendance_marker  FOREIGN KEY (marked_by)    REFERENCES users (user_id) ON DELETE RESTRICT
);

CREATE INDEX idx_attendance_meeting ON meeting_attendance (meeting_id);