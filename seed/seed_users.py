import random
from datetime import datetime, timedelta, timezone
import bcrypt

DEMO_PASSWORD = "Demo1234!"
TR_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
NOW = datetime.now(timezone.utc)

def email_for(first, last, i):
    return f"{first}.{last}{i}".translate(TR_ASCII).lower().replace(" ", "") + "@example.com"

def phone():
    return f"+90 5{random.randint(30, 59)} {random.randint(100, 999)} {random.randint(10, 99)} {random.randint(10, 99)}"

def seed(cur, fake, small=False):
    n_admin, n_instr, n_user = (2, 8, 30) if small else (5, 40, 255)
    n_rejected, n_pending = (2, 2) if small else (10, 5)

    pw_hash = bcrypt.hashpw(DEMO_PASSWORD.encode(), bcrypt.gensalt()).decode()

    fixed = {
        "ADMIN": "admin@fabersql.test",
        "INSTRUCTOR": "instructor@fabersql.test",
        "USER": "user@fabersql.test"
    }
    ids = {"ADMIN": [], "INSTRUCTOR": [], "USER": []}
    roles = ["ADMIN"] * n_admin + ["INSTRUCTOR"] * n_instr + ["USER"] * n_user

    for i, role in enumerate(roles):
        first, last = fake.first_name(), fake.last_name()
        email = fixed.pop(role) if role in fixed else email_for(first, last, i)
        created = NOW - timedelta(days=random.randint(60, 700))
        cur.execute("""
            INSERT INTO users (full_name, email, password_hash, phone_number, role, created_at)
            VALUES (%s, %s, %s, %s, %s, %s) RETURNING user_id""",
            (f"{first} {last}", email, pw_hash, phone(), role, created))
        ids[role].append(cur.fetchone()[0])

    for uid in random.sample(ids["USER"][1:], 6 if not small else 2):
        cur.execute("UPDATE users SET is_banned = TRUE WHERE user_id = %s", (uid,))

    for uid in random.sample(ids["USER"][1:], 4 if not small else 1):
        cur.execute("UPDATE users SET is_deleted = TRUE WHERE user_id = %s", (uid,))

    def apply(uid, status):
        submitted = NOW - timedelta(days=random.randint(40, 500))
        admin = random.choice(ids["ADMIN"]) if status != "PENDING" else None
        reviewed = submitted + timedelta(days=random.randint(1, 7)) if admin else None
        cur.execute("""
            INSERT INTO instructor_applications
            (user_id, background_info, status, submitted_at, reviewed_by, reviewed_at)
            VALUES (%s, %s, %s, %s, %s, %s)""",
            (uid, fake.paragraph(nb_sentences=4), status, submitted, admin, reviewed))

    for uid in ids["INSTRUCTOR"]:
        apply(uid, "APPROVED")

    cur.execute("SELECT user_id FROM users WHERE role = 'USER' AND NOT is_banned AND NOT is_deleted")
    active = [r[0] for r in cur.fetchall()]

    for uid in random.sample(active, n_rejected):
        apply(uid, "REJECTED")

    for uid in random.sample(active, n_pending):
        apply(uid, "PENDING")
