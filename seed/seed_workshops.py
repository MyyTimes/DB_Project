"""seed/seed_workshops.py (Eren): workshops, workshop_media, coupons."""
import random
import re
from datetime import datetime, timedelta, timezone

NOW = datetime.now(timezone.utc)
TEMPLATES = ["{} for Beginners", "Weekend {} Workshop", "{} Masterclass",
             "Intro to {}", "{}: Next Level", "{} Evening Class"]


def seed(cur, fake, small=False):
    n_workshops, n_coupons = (12, 6) if small else (120, 60)
    cur.execute("""SELECT category_id, name FROM categories
                   WHERE parent_id IS NOT NULL AND NOT is_deleted""")
    subs = cur.fetchall()
    cur.execute("SELECT user_id FROM instructors")
    instructors = [r[0] for r in cur.fetchall()]

    workshop_ids = []
    for _ in range(n_workshops):
        cat_id, cat_name = random.choice(subs)
        cur.execute("""
            INSERT INTO workshops (instructor_id, category_id, title, description,
                                   price, duration_minutes, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING workshop_id""",
            (random.choice(instructors), cat_id, random.choice(TEMPLATES).format(cat_name),
             fake.paragraph(nb_sentences=5), random.randrange(250, 2501, 50),
             random.choice([60, 90, 120, 150, 180, 240]),
             NOW - timedelta(days=random.randint(30, 600))))
        wid = cur.fetchone()[0]
        workshop_ids.append((wid, cat_name))
        for k in range(3):
            is_video = k == 2 and random.random() < 0.4
            url = (f"https://videos.example.com/fabersql/{wid}.mp4" if is_video
                   else f"https://picsum.photos/seed/fabersql-{wid}-{k}/800/600")
            cur.execute("""
                INSERT INTO workshop_media (workshop_id, media_url, media_type, is_thumbnail)
                VALUES (%s, %s, %s, %s)""",
                (wid, url, "VIDEO" if is_video else "IMAGE", k == 0))

    used_codes = set()
    for wid, cat_name in random.sample(workshop_ids, n_coupons):
        if random.random() < 0.6:
            dtype, value = "PERCENT", random.choice([5, 10, 15, 20, 25, 30])
        else:
            dtype, value = "FIXED", random.choice([50, 100, 150, 200, 300])
        base = re.sub(r"[^A-Z]", "", cat_name.upper())[:10] + str(value)
        code, n = base, 2
        while code in used_codes:
            code, n = f"{base}{n}", n + 1
        used_codes.add(code)
        valid_until = (NOW + timedelta(days=random.randint(10, 120)) if random.random() < 0.6
                       else NOW - timedelta(days=random.randint(1, 200)))
        cur.execute("""
            INSERT INTO coupons (workshop_id, code, discount_type, discount_value,
                                 usage_limit, valid_until)
            VALUES (%s, %s, %s, %s, %s, %s)""",
            (wid, code, dtype, value, random.randint(5, 50), valid_until))