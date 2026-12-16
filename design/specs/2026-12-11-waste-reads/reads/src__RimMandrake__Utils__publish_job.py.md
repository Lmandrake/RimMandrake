# Whole waste read: publish_job.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 61.
Read all 685 lines (28,370 bytes) at origin/main `3bc3713424de1b074611b85a74b328e0397084da` on
2026-12-16 by detached waste worker w12 on the Work Desktop (macOS). Source SHA256 at read:
`ab91554fbbdc3e8515bc80633dc489b02e3b1e4b691667e82cf2af1df898da64`; after the repair:
`f117f9dc1c54405d3e28245880a7719dd0259762ae4dd79ff71d60328f28f71c`.

## Before the read

The file exists. The only review record was the historical flag
`infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:3` (2026-12-01, Follow.to_end second alive()); no
reads/ report and no clean record after 2026-12-11 covered this file. That flag stays debt; this read neither
clears it nor declares the component CLEAN.

## Recurring callers

`publish.py`'s `__main__` calls `publish_job.entry` on every `./publish` that does not set `PUBLISH_INLINE`
(publish.py:4376); `publish.py:1865-1892` uses `RunWideQueue` on every wide worker publish. The queue's static timer
chain is `rm-clone-return.timer` -> `rm-clone-return.service` -> `detached_helper.py` -> `guiding_prose.py` ->
`publish.py` -> this file. Every rimflow `--publish` also lands through `./publish`. So `entry`, `_prune` and
`Follow.to_end` run on the landing path: significant by the method.

## Measured findings

- **Liveness look for every job record on every call, wasteful, fixed.** `_prune` called `j.alive()` before testing
  the record's age, so every record (young or old) cost one `_start_ticks` look; on macOS that is one `ps`
  subprocess. Measured on `~/dev/RimMandrake/.git/publish-jobs`: 59 records, all younger than `KEEP_S`, 0 old enough
  to remove; the old order made 59 looks taking 2.6 s of wall clock before each publish started. The age test now runs
  first; the same 59 records now cost 0 looks (0.003 s). Removal decisions are unchanged (the live/dead test still
  guards every removal). `t_prune_looks_at_a_process_only_for_an_expired_record` failed with 7 looks for 7 records
  (2 expired), then passed with 2, keeping the same records and removing the same expired dead one.
  On Linux the look is a `/proc` read, so the saving there is smaller: NOT MEASURED (no /proc here).
- **Liveness look every 50 ms while following, wasteful, fixed.** `Follow.to_end` polled `result.json` every
  `POLL_S` (0.05 s) and called `job.alive()` on each pass. Measured with a scripted 2 s worker: 31 `_start_ticks`
  looks (15.4 per second, each a `ps` spawn on macOS) for one follow. A publish that waits minutes for a tree-check
  slot multiplies this (about 900 `ps` spawns per minute of follow). Liveness is now looked at most every
  `ALIVE_S` (1 s); output and result are still read every `POLL_S`, and the result is re-read after a dead reading
  as before. The same probe now makes 2 looks. A worker that dies with no result still returns `DIED_EXIT`; the cost
  is at most 1 s later detection of a killed worker. `t_follow_looks_at_liveness_once_a_second` failed with 38 looks
  in a 2 s follow, then passed with 2, and checks the DIED_EXIT reading.

Both promises are added to `design/specs/2026-11-29-publish-outlives-its-caller/boundary.md`; `boundary_check.py`
reads 14 of 14 covered.

## Tests

`python3 src/RimMandrake/Utils/selftest_publish_job.py`: before the change 50 ok, `PASS: 0 red` (2 m 5 s); after,
53 ok, `PASS: 0 red`. The two new tests were each run against the old code first and failed as quoted above.

## Other categories and unknowns

- Dead code: `NO_START_EXIT`, `stdin_file_arg` and `call_key` have no caller outside this file, but each is used
  inside it; no dead definition found. No two deciders of one fact found: `Job.summary`, `entry` and `Follow` each
  read `result.json` for their own outcome; polish.
- Growth: `<git dir>/publish-jobs` is bounded by `KEEP_S`/`READ_KEEP_S` (measured 59 records, 24 KB each, all
  reported, oldest 12.1 h). `<RM_ROOT>/.publish-run-jobs/replaced/` gains one file per replaced job and nothing in
  this file removes it: unbounded by code. Daily count and bytes: COULD NOT LOOK (RM_ROOT is `/home/mandrake/rm` on
  the Linux machines; absent here). Listed, not fixed (no age limit invented).
- `entry` reads `job.json` back right after writing it (one extra read per call): polish.
- Linux `/proc` branches of `_start_ticks`, the systemd cgroup behaviour and the real timer cadence: NOT READ live
  (macOS host).
