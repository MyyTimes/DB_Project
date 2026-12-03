"""seed/seed_scheduling.py (Muhammed Yusuf): instructors, locations, sessions, session_meetings.

seed_part1 runs after users/applications and categories:   instructors, locations
seed_part2 runs after workshops:                           sessions, session_meetings

Rules kept (M2 §7):
- exactly one instructors row per INSTRUCTOR user; bio = text of their APPROVED application,
  approved_at = when the application was reviewed
- 1–3 sessions (groups) per workshop, about 60% finished and 40% upcoming, capacity 5–20
- about half are one-day workshops (1 meeting), the rest 4–8 week courses with 2 lessons a week
- end_time = start_time + the workshop's duration; times stored in UTC
- no two meetings of one instructor overlap
- remaining_capacity starts equal to capacity; the bookings seed lowers it for every
  PENDING / CONFIRMED booking it inserts
"""
import random
from datetime import datetime, time, timedelta, timezone

NOW = datetime.now(timezone.utc)
TODAY = NOW.date()
TURKEY_TZ = timezone(timedelta(hours=3))  # Turkey: fixed UTC+3, no daylight saving

CITIES = {
    "Istanbul": ["Kadıköy", "Beşiktaş", "Beyoğlu", "Üsküdar", "Şişli", "Bakırköy"],
    "Ankara":   ["Çankaya", "Keçiören", "Yenimahalle", "Etimesgut"],
    "Izmir":    ["Konak", "Karşıyaka", "Bornova", "Buca"],
    "Bursa":    ["Nilüfer", "Osmangazi", "Yıldırım"],
    "Antalya":  ["Muratpaşa", "Konyaaltı", "Kepez"],
}
VENUE_KINDS = ["Sanat Atölyesi", "Mutfak Stüdyosu", "Kültür Merkezi", "Müzik Evi",
               "Fotoğraf Stüdyosu", "Zanaat Evi", "Tasarım Atölyesi", "Hobi Merkezi"]

# (weekdays, label) for multi-week courses; Monday = 0
COURSE_PATTERNS = [((0, 2), "Mon–Wed"), ((1, 3), "Tue–Thu"), ((5, 6), "Sat–Sun"), ((2, 4), "Wed–Fri")]
LESSON_HOURS = [10, 13, 16, 19]  # Turkey time


# ---------------------------------------------------------------- part 1

def seed_part1(cur, fake, small=False):
    _seed_instructors(cur, fake)
    _seed_locations(cur, fake, 8 if small else 30)


def _seed_instructors(cur, fake):
    cur.execute("SELECT name FROM categories WHERE parent_id IS NOT NULL AND NOT is_deleted")
    expertise_choices = [r[0] for r in cur.fetchall()] or ["Pottery", "Cooking", "Photography"]

    # One row per INSTRUCTOR user, taken from their approved application.
    cur.execute("""
        SELECT u.user_id, a.background_info, a.reviewed_at
        FROM users u
        JOIN instructor_applications a
          ON a.user_id = u.user_id AND a.status = 'APPROVED'
        WHERE u.role = 'INSTRUCTOR'
        ORDER BY u.user_id
    """)
    for user_id, background, reviewed_at in cur.fetchall():
        expertise = random.choice(expertise_choices)
        qualifications = random.choice([
            None,
            f"{random.randint(3, 20)} years of experience in {expertise.lower()}.",
            f"Certified {expertise.lower()} instructor.",
            f"Graduated from {fake.city()} Fine Arts; {random.randint(2, 10)} years of teaching.",
        ])
        cur.execute("""
            INSERT INTO instructors (user_id, bio, expertise, qualifications, approved_at)
            VALUES (%s, %s, %s, %s, %s)""",
            (user_id, background, expertise, qualifications, reviewed_at or NOW))


def _seed_locations(cur, fake, n_locations):
    city_district = [(c, d) for c, ds in CITIES.items() for d in ds]
    used = set()
    while len(used) < n_locations:
        city, district = random.choice(city_district)
        venue = f"{district} {random.choice(VENUE_KINDS)}"
        address = f"{fake.street_name()} No:{random.randint(1, 120)}"
        if (venue, address) in used:
            continue
        used.add((venue, address))
        cur.execute("""
            INSERT INTO locations (venue_name, city, district, address)
            VALUES (%s, %s, %s, %s)""",
            (venue, city, district, address))


# ---------------------------------------------------------------- part 2

def seed_part2(cur, fake, small=False):
    cur.execute("""
        SELECT workshop_id, instructor_id, duration_minutes
        FROM workshops
        WHERE NOT is_deleted
        ORDER BY workshop_id
    """)
    workshops = cur.fetchall()
    cur.execute("SELECT location_id FROM locations")
    location_ids = [r[0] for r in cur.fetchall()]

    busy = {}  # instructor_id -> list of (start, end) already scheduled
    for workshop_id, instructor_id, duration in workshops:
        for _ in range(random.randint(1, 3)):
            plan = _plan_group(duration, busy.setdefault(instructor_id, []))
            if plan is None:
                continue  # could not find a free slot for this instructor; skip this group
            group_name, meetings = plan
            busy[instructor_id].extend(meetings)

            capacity = random.randint(5, 20)
            cur.execute("""
                INSERT INTO sessions (workshop_id, location_id, group_name, capacity, remaining_capacity)
                VALUES (%s, %s, %s, %s, %s) RETURNING session_id""",
                (workshop_id, random.choice(location_ids), group_name, capacity, capacity))
            session_id = cur.fetchone()[0]
            cur.executemany("""
                INSERT INTO session_meetings (session_id, start_time, end_time)
                VALUES (%s, %s, %s)""",
                [(session_id, start, end) for start, end in meetings])


def _plan_group(duration, instructor_busy, attempts=20):
    """Pick dates and a time for one group that do not overlap the instructor's other lessons."""
    for _ in range(attempts):
        finished = random.random() < 0.6
        hour = random.choice(LESSON_HOURS)

        if random.random() < 0.5:  # one-day workshop
            day = _random_day(finished, weeks=0)
            days = [day]
            group_name = f"One-day · {day:%a} {hour:02d}:00"
        else:                       # multi-week course
            weekdays, label = random.choice(COURSE_PATTERNS)
            weeks = random.randint(4, 8)
            first = _random_day(finished, weeks)
            days = [first + timedelta(days=i) for i in range(weeks * 7) if (first + timedelta(days=i)).weekday() in weekdays]
            group_name = f"{label} {hour:02d}:00 group"

        meetings = [_to_utc(d, hour, duration) for d in days]
        if finished and meetings[-1][1] >= NOW:
            continue  # a "finished" group must be over by now
        if not finished and meetings[0][0] <= NOW:
            continue  # an "upcoming" group must start in the future
        if not any(_overlaps(m, b) for m in meetings for b in instructor_busy):
            return group_name, meetings
    return None


def _random_day(finished, weeks):
    if finished:  # finished between ~10 months and ~2 weeks ago
        return TODAY - timedelta(days=random.randint(14 + weeks * 7, 300))
    return TODAY + timedelta(days=random.randint(3, 90))


def _to_utc(day, hour, duration):
    start = datetime.combine(day, time(hour), tzinfo=TURKEY_TZ).astimezone(timezone.utc)
    return start, start + timedelta(minutes=duration)


def _overlaps(a, b):
    return a[0] < b[1] and b[0] < a[1]
