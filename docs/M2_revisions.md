# Changes from Milestone 2

The tables, columns, data types, CHECK, foreign key and ON DELETE rules match M2 Section 6.

## Significant differences:

| Affected table / component | Previous design (M2) | Implemented design | Reason for change |
|---|---|---|---|
| users, instructor_applications, workshop_media, bookings, waitlist_entries | Conditional uniqueness listed as table constraints ("UNIQUE … WHERE …") | Partial unique indexes (`CREATE UNIQUE INDEX … WHERE …`) | PostgreSQL supports conditional uniqueness only as an index; the rules are unchanged |
| Login (FR-02) | JWT returned at login | Planned for M3: Flask signed session cookie | The app uses server-rendered pages, so a separate token API is not needed |
| Archiving (NFR-08) | `archive_old_sessions()` procedure and `*_archive` tables | Not implemented yet; planned for M4 | Milestone 3 focuses on the core schema, data and main routes |