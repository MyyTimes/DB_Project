import argparse
import os
import random
import psycopg2
from dotenv import load_dotenv
from faker import Faker
from seed import seed_users
from seed import seed_catalogue
from seed import seed_scheduling
from seed import seed_workshops
from seed import seed_bookings

TABLES = [
    "users", "instructor_applications", "audit_logs", "categories",
    "instructors", "locations", "workshops", "workshop_media", "coupons",
    "sessions", "session_meetings", "bookings", "payments", "certificates", 
    "meeting_attendance", "waitlist_entries", "reviews",
]
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--small", action="store_true")
    small = ap.parse_args().small

    load_dotenv()
    random.seed(42)
    Faker.seed(42)
    fake = Faker("tr_TR")

    db_url = os.environ.get("OWNER_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not db_url:
        db_url = "postgresql://fabersql_owner:change-me-owner@localhost:5432/fabersql"

    conn = psycopg2.connect(db_url)
    with conn, conn.cursor() as cur:
        steps = [
            ("users, applications", lambda: seed_users.seed(cur, fake, small)),
            # Diger arkadaslarin dosyalari geldikce sirayla yorumdan cikarilacak:
            ("categories", lambda: seed_catalogue.seed_categories(cur, fake, small)),
            ("instructors, locations", lambda: seed_scheduling.seed_part1(cur, fake, small)),
            ("workshops, media, coupons", lambda: seed_workshops.seed(cur, fake, small)),
            ("sessions, meetings", lambda: seed_scheduling.seed_part2(cur, fake, small)),
            ("bookings, payments, certificates, audit", lambda: seed_bookings.seed(cur, small)),
            ("waitlist, reviews", lambda: seed_catalogue.seed_waitlist_reviews(cur, fake, small)),
        ]

        for label, run in steps:
            print("seeding", label)
            run()

        print("\n=== TABLO SATIR SAYILARI ===")
        for table in TABLES:
            cur.execute(f"SELECT COUNT(*) FROM {table}")
            print(f"{table:26} {cur.fetchone()[0]:>7}")

    conn.close()

if __name__ == "__main__":
    main()
