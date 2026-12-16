# Whole waste read: judge_calibration_watch.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 113.
Read all 283 lines (13,722 bytes) at origin/main `cfe4c171aee67a8877e6727992d3b70bdf594ead` on 2026-12-16
by detached waste worker w3 on the Work Desktop (macOS). Source SHA256 before the read:
`0baac202477ba73c838c3f6e092743520e50ebde9c7b78d5ef5a557ed99f96f6`; after the repair:
`a8189aa1ce76dd61e5afbbc47268b977c57d3d9cba276c8cf3b73a53af934458`. Before landing, origin/main moved to
`eea882458dff6563316a46796af7486809cee500`, and this file and `refusal_contract.py` were unchanged there.

## Before the read

No `reads/` report and no clean `code_review` record dated after 2026-12-11 covered this file. The historical record
is the flag `infrastructure/state/code_review/flags/BENCH.jsonl:548` (2026-12-07). This read does not clear that
flag and does not declare the component CLEAN. The `art_calibration.py` report names this file only as a module that it
did not read. The newest commit of the source was `f5350b5f95`.

## Recurring caller

`maturation_dispatch.py` (about line 10991) calls `judge_calibration_watch.tick(now)` on each applied dispatch pass
(`apply and not fx`). The queue's static chain also goes through `rm-clone-return.timer` -> `detached_helper.py` ->
`guiding_prose.py` -> `role_models.py`. `role_models.py` names this file only in a string (`_GATE`), so the dispatch
tick is the real recurring caller. The dispatcher's tick timer is a systemd unit on SteveDesktop. Enabled timers and
the tick cadence: COULD NOT LOOK (macOS has no systemd).

## Measured findings

- **Each brief was hashed twice for each family on each tick. Category: wasteful. Fixed.** `readings()` called
  `RC.stale(fam, row)`, which hashes the brief, and then called `RC.brief_hash` again for `key`. On the live registry
  (`infrastructure/state/judge_calibration/`, 17 families, 1 free), counted by wrapping `RC.brief_hash`, one
  `readings()` took 34 hash calls. The registry has only 13 distinct briefs: 7 families share one brief, `02cf3cc1f8e68738`.
  One hash of all 17 briefs took 1,655 ms, about 0.1 s each, because each hash reads and parses its files through
  `brief_text.rule_bytes`. The repair adds an optional `key=` to `refusal_contract.stale` and keeps one decider of
  staleness. `readings()` now hashes each distinct brief once and passes the key in. On the live registry, wall time
  for 5 runs fell from 3.00 / 3.42 / 2.93 / 3.06 / 3.22 s to 0.90 / 0.85 / 1.06 / 1.20 / 0.96 s (second set: 3.71 /
  2.92 / 3.10 / 3.08 / 3.53 s before, 0.90 / 0.90 / 1.08 / 0.94 / 0.92 s after). The hash count fell from 34 to 13.
  The (family, status, stale, key, free) rows for all 17 families are identical before and after. The run is on
  macOS with `RM_REFUSAL_DIR` set to a scratch folder, because the real `/mnt/d/...` store does not exist here. The
  new test `t_readings_hash_each_distinct_brief_once` uses two families with one brief. It failed on the old code with
  4 hash calls and passed on the new code with 1. The page has a new promise of the same name in
  `design/specs/2026-12-07-keep-judge-authority/boundary.md`.
- **`MODEL_ROWS` had no reader. Category: dead. Fixed (deleted).** `grep -rn MODEL_ROWS src --include=*.py` found
  only its definition line.

## Listed, not fixed

- **`key_of(family)` has no production caller. Category: dead, listed.** A search for `W.key_of` and
  `judge_calibration_watch.key_of` found only `selftest_judge_authority.py` (lines 114, 148 and 164). The tests use
  `key_of` as their oracle for the hash that `tick` launches at. To delete it, those three tests must change, so it is
  left for the page's owner. Cost: none at run time.
- **The registry is loaded 18 times in one `readings()`. Category: wasteful, polish.** `RC.status(fam)` calls
  `load_calibration()` again for each family. The count is 18 calls of about 0.16 ms each, about 3 ms for each tick.
  That is below the method's bar.
- **`tick()` reads and writes `alarms.json` for each CALIBRATED family. Category: wasteful, polish.** `RC.clear` reads
  `alarms.json` whole for each family that reads CALIBRATED: up to 16 reads for each tick, and a write only when the
  row is open. Size and time of `alarms.json` on the real store: COULD NOT LOOK (the store is on `/mnt/d` of the
  Linux host).
- **`calibration_watch.json` keeps one entry for each brief hash that a family ever had. Category: unbounded-growth,
  listed.** `tick()` reads and writes the whole book on each tick. Each new brief edit of a non-free family adds one
  entry, and no code trims the book. Live size and growth rate: COULD NOT LOOK (the book is in the real refusal store on
  the Linux host). The job handoff rule says not to invent age limits, so there is no fix here.
- **`_ensure_family_book` converts the old single-hash book shape. Category: stale-requirement, listed.** The old
  shape (`key`/`tries`/`at` at the family level) is converted on each read. Whether any live book still holds the old
  shape: COULD NOT LOOK. The branch is safe to keep until a reading of the live book shows no old-shape family.
- `default_launcher` imports `list_dispatch` and loads its config only on a launch path, which runs at most once for
  each tick. No finding.

## Tests before and after

On origin/main before the change, `python3 src/RimMandrake/rimflow/selftest_judge_authority.py` gave 0 failures (23 s).
After the repair: 0 failures, including the new test.
After the repair, these also passed: `selftest_refusal_contract.py` (PASS), `selftest_judge_calibration.py` (PASS),
`selftest_brief_text.py` (ALL PASS), `selftest_look_judge_calibration.py` (PASS),
`selftest_art_walk_look_calibration.py` (PASS) and `selftest_void_counters.py` (102 checks, 0 FAIL).
`judge_calibration_watch.py status` still prints one line for each family.

## NOT READ

- The full `refusal_contract.py` file: only `load_calibration`, `brief_hash`, `generated`, `free_key`, `free_status`,
  `status`, `stale`, `_read`, `_write`, `alarm` and `clear` were read.
- `maturation_dispatch.look_cal_unit`, `unit_active` and `watch_cal_dir`, and `list_dispatch.claude_pause_reason`.
- A real `tick()` against the live store, and a real calibration unit. No unit was launched and no model ran.
