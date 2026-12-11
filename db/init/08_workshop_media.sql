CREATE TABLE workshop_media (
    media_id     SERIAL       PRIMARY KEY,
    workshop_id  INTEGER      NOT NULL,
    media_url    VARCHAR(500) NOT NULL,
    media_type   VARCHAR(10)  NOT NULL,
    is_thumbnail BOOLEAN      NOT NULL DEFAULT FALSE,
    CONSTRAINT fk_media_workshop FOREIGN KEY (workshop_id) REFERENCES workshops (workshop_id) ON DELETE CASCADE,
    CONSTRAINT chk_media_type    CHECK (media_type IN ('IMAGE', 'VIDEO')),
    -- weak entity: the partial key media_url identifies a media item within its workshop
    CONSTRAINT uq_media_workshop_url UNIQUE (workshop_id, media_url)
);

CREATE UNIQUE INDEX uq_media_one_thumbnail
    ON workshop_media (workshop_id)
    WHERE is_thumbnail = TRUE;

CREATE INDEX idx_media_workshop ON workshop_media (workshop_id);