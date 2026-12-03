"""Raw SQL for the workshops table (owner: Eren Oğuz)."""

LIST_WORKSHOPS = """
    SELECT w.workshop_id, w.title, c.name AS category, w.price, w.duration_minutes
    FROM workshops w
    JOIN categories c ON c.category_id = w.category_id
    WHERE NOT w.is_deleted AND NOT c.is_deleted
    ORDER BY w.created_at DESC, w.workshop_id
    LIMIT %s OFFSET %s
"""