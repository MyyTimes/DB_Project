"""Raw SQL for the locations table (owner: Muhammed Yusuf Yıldız)."""

# Read: all venues, optionally filtered by city, with how many sessions each one hosts.
LIST_LOCATIONS = """
    SELECT l.location_id, l.venue_name, l.city, l.district, l.address,
           COUNT(s.session_id) AS session_count
    FROM locations l
    LEFT JOIN sessions s ON s.location_id = l.location_id
    WHERE (%(city)s::text IS NULL OR l.city = %(city)s)
    GROUP BY l.location_id
    ORDER BY l.city, l.district, l.venue_name
"""

LIST_CITIES = "SELECT DISTINCT city FROM locations ORDER BY city"

GET_LOCATION = """
    SELECT location_id, venue_name, city, district, address
    FROM locations
    WHERE location_id = %s
"""

# Create
INSERT_LOCATION = """
    INSERT INTO locations (venue_name, city, district, address)
    VALUES (%(venue_name)s, %(city)s, %(district)s, %(address)s)
    RETURNING location_id
"""

# Update
UPDATE_LOCATION = """
    UPDATE locations
    SET venue_name = %(venue_name)s,
        city       = %(city)s,
        district   = %(district)s,
        address    = %(address)s
    WHERE location_id = %(location_id)s
"""

# Delete (sessions.location_id is ON DELETE RESTRICT, so a venue with sessions cannot be deleted)
DELETE_LOCATION = "DELETE FROM locations WHERE location_id = %s"
