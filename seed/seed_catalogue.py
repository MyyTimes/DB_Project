import random
from datetime import datetime, timedelta, timezone

NOW = datetime.now(timezone.utc)

COMMENTS = {
    5: ["Harika bir atölyeydi, kesinlikle tekrar katılırım.", "Eğitmen çok ilgiliydi, her şeyi sabırla anlattı."],
    4: ["Çok keyifliydi, sadece biraz daha uzun olabilirdi.", "Malzemeler kaliteliydi, ortam güzeldi."],
    3: ["Fena değildi ama grup biraz kalabalıktı.", "İçerik iyiydi, tempo biraz hızlıydı."],
    2: ["Beklediğimden daha temel bir içerikti."],
    1: ["Ders geç başladı ve malzemeler eksikti."],
}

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

def seed_waitlist_reviews(cur, fake, small=False):
    cur.execute("""
        SELECT s.session_id, w.instructor_id
        FROM sessions s
        JOIN workshops w        ON w.workshop_id = s.workshop_id
        JOIN session_meetings m ON m.session_id  = s.session_id
        WHERE s.remaining_capacity = 0
        GROUP BY s.session_id, w.instructor_id
        HAVING MIN(m.start_time) > NOW()""")
    full = cur.fetchall()
    cur.execute("""SELECT user_id FROM users
                   WHERE role <> 'ADMIN' AND NOT is_banned AND NOT is_deleted""")
    users = [r[0] for r in cur.fetchall()]
    per_session = max(1, (15 if small else 150) // max(1, len(full)))
    for sid, instr in full:
        cur.execute("SELECT user_id FROM bookings WHERE session_id = %s AND status <> 'CANCELLED'", (sid,))
        booked = {r[0] for r in cur.fetchall()}
        pool = [u for u in users if u != instr and u not in booked]
        joined = NOW - timedelta(days=random.randint(5, 12))
        for uid in random.sample(pool, min(per_session, len(pool))):
            joined += timedelta(hours=random.randint(1, 12))
            status = "EXPIRED" if random.random() < 0.15 else "WAITING"
            cur.execute("""INSERT INTO waitlist_entries (user_id, session_id, joined_at, status)
                           VALUES (%s, %s, %s, %s)""", (uid, sid, joined, status))

    cur.execute("""
        SELECT b.booking_id, MAX(m.end_time)
        FROM bookings b JOIN session_meetings m ON m.session_id = b.session_id
        WHERE b.status = 'CONFIRMED' AND b.is_attended
        GROUP BY b.booking_id ORDER BY b.booking_id""")
    attended = cur.fetchall()
    for bid, ended in random.sample(attended, min(len(attended), 50 if small else 500)):
        rating = random.choices([1, 2, 3, 4, 5], weights=[3, 5, 12, 35, 45])[0]
        comment = random.choice(COMMENTS[rating]) if random.random() < 0.85 else None
        created = min(ended + timedelta(days=random.randint(1, 14)), NOW)
        cur.execute("""
            INSERT INTO reviews (booking_id, rating, comment, is_anonymous, created_at)
            VALUES (%s, %s, %s, %s, %s)""",
            (bid, rating, comment, random.random() < 0.2, created))