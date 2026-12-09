# Changes from Milestone 2

The tables, columns, data types, CHECK, foreign key and ON DELETE rules match M2 Section 6.

## Significant differences:

| Affected table / component | Previous design (M2) | Implemented design | Reason for change |
|---|---|---|---|
| users, instructor_applications, workshop_media, bookings, waitlist_entries | Conditional uniqueness listed as table constraints ("UNIQUE … WHERE …") | Partial unique indexes (`CREATE UNIQUE INDEX … WHERE …`) | PostgreSQL supports conditional uniqueness only as an index; the rules are unchanged |
| Login (FR-02) | JWT returned at login | Implemented: Flask signed session cookie (`session["user_id"]`) with `bcrypt` password hashing and a `before_request` loader (`g.user_id`, `g.role`, `g.full_name`) | The app uses server-rendered Jinja2 pages, so HttpOnly signed session cookies are simpler, safer against XSS token theft, and need no separate token API |
| Archiving (NFR-08) | `archive_old_sessions()` procedure and `*_archive` tables | Not implemented yet; planned for M4 | Milestone 3 focuses on the core schema, data and main routes |
| coupons (EO-1) | No price snapshot (`base_price`) or creation timestamp (`created_at`); discount calculated against current `workshops.price` | Added `base_price` (`>= 0`) and `created_at` columns with `CHECK` constraints (`discount_value <= base_price` for `FIXED`, `valid_until > created_at`); Q-04 uses `bookings.list_price` | Prevents retroactively altering coupon discount amounts and historical performance reports when an instructor updates `workshops.price` later (TA note 7) |