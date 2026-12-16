# Later list: polish for judge authority and narrowed calibration briefs

One line per claim, beside `boundary.md`.

- `infrastructure/state/judge_calibration/operations_alarm_stop.json` (`note`) still says a `dispatcher_schedule.json` edit resets it, predating the 2026-12-07 narrowing.
- `infrastructure/state/judge_calibration/art_judge_brief.json` (`cases` prose) still says "the 6 NOT_ACCEPT rows" and "the 3 ACCEPT rows" of `regression.jsonl`, while `regression.jsonl` and `planted` now carry 8 non-taste `NOT_ACCEPT` and 4 non-taste `ACCEPT` rows.
- `src/RimMandrake/rimflow/judge_calibration_watch.py` (`readings`) and `design/specs/2026-12-07-keep-judge-authority/boundary.md:98`: on the live 17-family registry (12 distinct briefs, not 13), `readings()` makes 13 `brief_hash` calls (777 ms total) because `maturation_advance` (`free_check`) is hashed once in `readings()` and a second time inside `RC.status` -> `RC.free_status` -> `RC.free_key` (302 ms extra on `maturation.py`, ~39% of `readings()`, and `tick()` discards `free` rows); `readings()` also calls `RC.load_calibration()` 17 extra times (6.8 ms) via `RC.status(fam)` (risk: every dispatch tick pays ~302 ms redundant `brief_hash` work on `maturation.py` and breaks `readings-hash-each-distinct-brief-once` for `free_check` families).
