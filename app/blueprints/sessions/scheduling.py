"""Turns "Tue + Thu, 19:00, 1 Feb – 31 Mar" into one (start, end) pair per lesson.

Instructors enter times in Turkey time; the database stores TIMESTAMPTZ in UTC (NFR-07).
"""
from datetime import datetime, timedelta, timezone

# Turkey has used a fixed UTC+3 offset since 2016 (no daylight saving).
TURKEY_TZ = timezone(timedelta(hours=3))

WEEKDAYS = [(0, "Mon"), (1, "Tue"), (2, "Wed"), (3, "Thu"), (4, "Fri"), (5, "Sat"), (6, "Sun")]

MAX_MEETINGS = 120         # about one year of two lessons a week
MAX_RANGE_DAYS = 366


def generate_meetings(start_date, end_date, weekdays, start_time, duration_minutes):
    """Every date between start_date and end_date (inclusive) whose weekday is in `weekdays`.

    If start_date == end_date it is a one-day workshop and `weekdays` is ignored.
    Returns a list of (start_utc, end_utc) datetimes.
    """
    if start_date == end_date:
        days = [start_date]
    else:
        days = [
            start_date + timedelta(days=i)
            for i in range((end_date - start_date).days + 1)
            if (start_date + timedelta(days=i)).weekday() in weekdays
        ]

    meetings = []
    for day in days:
        start = datetime.combine(day, start_time, tzinfo=TURKEY_TZ).astimezone(timezone.utc)
        meetings.append((start, start + timedelta(minutes=duration_minutes)))
    return meetings
