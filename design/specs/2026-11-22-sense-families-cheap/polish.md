# Polish beside `design/specs/2026-11-22-sense-families-cheap/boundary.md`

- not handled (for the page's DOES NOT SURVIVE): `file_held(with_queue=True)` empties `filing_queue.json` after it files; a "cleared" note that an alarm pass queues between the filer's read and its empty write is lost (a race between two passes).
