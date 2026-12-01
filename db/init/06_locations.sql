-- Table 5: locations
-- Owner: Muhammed Yusuf Yıldız
-- Venues where sessions take place; city is used by the FR-07 location filter.

CREATE TABLE locations (
    location_id  SERIAL       PRIMARY KEY,
    venue_name   VARCHAR(100) NOT NULL,
    city         VARCHAR(50)  NOT NULL,
    district     VARCHAR(50)  NOT NULL,
    address      VARCHAR(255) NOT NULL,
    CONSTRAINT uq_locations_venue_address UNIQUE (venue_name, address)
);

CREATE INDEX idx_locations_city ON locations (city);
