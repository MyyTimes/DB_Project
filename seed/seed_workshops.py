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
        price = random.randrange(250, 2501, 50)
        w_created_at = NOW - timedelta(days=random.randint(30, 600))
        cur.execute("""
            INSERT INTO workshops (instructor_id, category_id, title, description,
                                   price, duration_minutes, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING workshop_id""",
            (random.choice(instructors), cat_id, random.choice(TEMPLATES).format(cat_name),
             fake.paragraph(nb_sentences=5), price,
             random.choice([60, 90, 120, 150, 180, 240]),
             w_created_at))
        wid = cur.fetchone()[0]
        workshop_ids.append((wid, cat_name, price, w_created_at))
        for k in range(3):
            is_video = k == 2 and random.random() < 0.4
            SAMPLE_VIDEOS = [
                "https://www.w3schools.com/html/mov_bbb.mp4",
                "https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4",
            ]

            url = (
                random.choice(SAMPLE_VIDEOS)
                if is_video
                else f"https://picsum.photos/seed/fabersql-{wid}-{k}/800/600"
            )
            cur.execute("""
                INSERT INTO workshop_media (workshop_id, media_url, media_type, is_thumbnail)
                VALUES (%s, %s, %s, %s)""",
                (wid, url, "VIDEO" if is_video else "IMAGE", k == 0))

    used_codes = set()
    for wid, cat_name, price, w_created_at in random.sample(workshop_ids, n_coupons):
        if random.random() < 0.6:
            dtype, value = "PERCENT", random.choice([5, 10, 15, 20, 25, 30])
        else:
            dtype = "FIXED"
            raw_val = random.choice([50, 100, 150, 200, 300])
            value = min(raw_val, price)  # chk_coupons_fixed_max garantisi

        base = re.sub(r"[^A-Z]", "", cat_name.upper())[:10] + str(value)
        code, n = base, 2
        while code in used_codes:
            code, n = f"{base}{n}", n + 1
        used_codes.add(code)

        if random.random() < 0.6:
            # Aktif kupon
            created_at = max(w_created_at, NOW - timedelta(days=random.randint(1, 20)))
            valid_until = NOW + timedelta(days=random.randint(10, 120))
        else:
            # Süresi geçmiş kupon (chk_coupons_valid_dates için created_at < valid_until olmalı)
            valid_until = NOW - timedelta(days=random.randint(1, 150))
            created_at = valid_until - timedelta(days=random.randint(15, 60))

        cur.execute("""
            INSERT INTO coupons (workshop_id, code, discount_type, discount_value,
                                 base_price, usage_limit, created_at, valid_until)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            (wid, code, dtype, value, price, random.randint(5, 50), created_at, valid_until))