# Polish: old companion claim guard (a record; nobody works it)

- 2026-12-16 (outside reviewer scan): `src/RimMandrake/rimflow/companion_guard.py` lines 63 and 80 drop stderr when `git fetch` fails, because `_git()` returns stdout only.
- 2026-12-16 (outside reviewer scan): `src/RimMandrake/rimflow/companion_guard.py` lines 224-225 call `judge()` five times in `status()`, hashing the current source five times instead of once.
- 2026-12-16 (outside reviewer scan): `design/specs/2026-12-16-old-companion-claim-guard/boundary.md` lines 60 and 69 say `status` runs the far clone's `companion_guard.py`, while `far_facts()` pipes its own source over stdin.
