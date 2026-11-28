# Polish beside `design/specs/2026-11-22-sense-families-cheap/boundary.md`

- The promise an-unreadable-series-is-not-blind does not say that an unreadable carried family carries only its `._collector` point, with none of its other points (`ops_watch.py` `run()`, compose branch). The code is right.
- not handled (for the page's DOES NOT SURVIVE): `file_held(with_queue=True)` empties `filing_queue.json` after it files; a "cleared" note that an alarm pass queues between the filer's read and its empty write is lost (a race between two passes).
