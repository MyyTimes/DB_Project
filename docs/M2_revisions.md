# Changes from Milestone 2

The tables, columns, data types, CHECK, foreign key and ON DELETE rules match M2 Section 6.

## Significant differences:

| Affected table / component | Previous design (M2) | Implemented design | Reason for change |
|---|---|---|---|
| users, instructor_applications, workshop_media, bookings, waitlist_entries | Conditional uniqueness listed as table constraints ("UNIQUE … WHERE …") | Partial unique indexes (`CREATE UNIQUE INDEX … WHERE …`) | PostgreSQL supports conditional uniqueness only as an index; the rules are unchanged |
| Login (FR-02) | JWT returned at login | Implemented: Flask signed session cookie (`session["user_id"]`) with `bcrypt` password hashing and a `before_request` loader (`g.user_id`, `g.role`, `g.full_name`) | The app uses server-rendered Jinja2 pages, so HttpOnly signed session cookies are simpler, safer against XSS token theft, and need no separate token API |
| Archiving (NFR-08) | `archive_old_sessions()` procedure and six `*_archive` tables | Implemented: seven `*_archive` tables and `archive_old_sessions(interval)` in `db/init/18_archive.sql` | `meeting_attendance` (added after M2) references `bookings` with RESTRICT, so it needs its own archive table; the web app can read the archive but not change it or run the procedure |
| coupons (EO-1) | No price snapshot (`base_price`) or creation timestamp (`created_at`); discount calculated against current `workshops.price` | Added `base_price` (`>= 0`) and `created_at` columns with `CHECK` constraints (`discount_value <= base_price` for `FIXED`, `valid_until > created_at`); Q-04 measures the discount from `coupons.base_price` | Prevents retroactively altering coupon discount amounts and historical performance reports when an instructor updates `workshops.price` later (TA feedback) |
| workshop_media | Weak entity with partial key `media_url`, no constraint for it | `UNIQUE (workshop_id, media_url)` (`uq_media_workshop_url`) | Enforces the partial key of the weak entity; the add-media route already reports the duplicate to the user |
| bookings, meeting_attendance (new) | Attendance stored as one `is_attended` flag per booking | `meeting_attendance`: one row per booking and lesson; `is_attended` kept as a derived summary (present at ≥ 80 % of the lessons of a finished group) | TA feedback: in a multi-week course one flag cannot tell 3 lessons from 16 |
| bookings | Discount measured against the current `workshops.price` | `list_price` stores the price at booking time; discount = `list_price − final_price`; CHECK `final_price <= list_price` (Q-04 uses the coupon's `base_price`, which equals `list_price` for coupon bookings) | TA feedback: a later price change must not change past discounts and reports |
| bookings, session_meetings | — | `UNIQUE (booking_id, session_id)`, `UNIQUE (meeting_id, session_id)` | Targets of the composite FKs that keep attendance inside the booking's own group |