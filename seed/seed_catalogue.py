CATEGORIES = {
    "Arts & Crafts": ["Pottery", "Painting", "Jewellery Making", "Woodworking"],
    "Cooking":       ["Baking", "Turkish Cuisine", "Italian Cuisine", "Coffee & Barista"],
    "Music & Dance": ["Guitar", "Piano", "Latin Dance", "Folk Dance"],
    "Photography":   ["Portrait Photography", "Street Photography", "Mobile Photography", "Photo Editing"],
    "Textile":       ["Knitting", "Sewing", "Embroidery", "Weaving"],
}


def seed_categories(cur, fake, small=False):
    for main, subs in CATEGORIES.items():
        cur.execute(
            """INSERT INTO categories (name, description)
               VALUES (%s, %s) RETURNING category_id""",
            (main, f"All {main.lower()} workshops"),
        )
        parent_id = cur.fetchone()[0]

        for sub in subs:
            cur.execute(
                """INSERT INTO categories (parent_id, name, description)
                   VALUES (%s, %s, %s)""",
                (parent_id, sub, f"{sub} workshops in the {main} category"),
            )