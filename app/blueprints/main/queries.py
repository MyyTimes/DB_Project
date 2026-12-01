"""Raw SQL used by the main blueprint."""

HEALTH_CHECK = """
    SELECT current_database()          AS database,
           current_user                AS db_user,
           current_setting('TimeZone') AS timezone,
           NOW()                       AS db_time,
           version()                   AS version
"""

LIST_TABLES = """
    SELECT table_name
    FROM information_schema.tables
    WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
    ORDER BY table_name
"""
