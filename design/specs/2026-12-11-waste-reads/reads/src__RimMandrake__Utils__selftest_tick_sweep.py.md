# Whole waste read: selftest_tick_sweep.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 271.
Read all 295 lines (13,402 bytes) at origin/main `d43c1be7078bbfd3ba1a93cf06715b2dd1bb8203` on 2026-12-16,
on the Work Desktop (macOS) by detached waste worker w10. Source SHA256:
`dae9dcd9a2de588d0596929daf7e5019ce628c7fd98bac71c1501667a534fac5`. No code change.

## Before the read

The newest review of this file was the flag at `infrastructure/state/code_review/flags/BENCH.jsonl:84`,
2026-11-28. No clean record and no `reads/` report after 2026-12-11 covered this file. The sibling report
`reads/src__RimMandrake__Utils__tick_sweep.py.md` (position 199) read `tick_sweep.py`, and it added this file's
`t_root_removed_when_an_importer_exits` check. That report does not cover this file as a whole. The flag stays as
debt; this waste read does not clear it. The file's newest commit was `129dfd6ba3`.

## Callers

No timer reaches the file: no unit under `src/RimMandrake/Utils/systemd` or `infrastructure/*/` names it.
The landing door runs it at `./publish` when its declared inputs change
(`src/RimMandrake/Utils/pipeline_tests.d/tests/Utils.selftest_tick_sweep.py.json`, input
`design/specs/2026-11-27-tick-sweep/boundary.md`). `boundary_check` reads its `main()` for test names. This is
a landing path, so a finding here is significant.

## Measurements

- Whole run, `python3 src/RimMandrake/Utils/selftest_tick_sweep.py`: rc 0, 0 FAIL. Wall time 31.7 s; user CPU
  3.7 s; system CPU 10.4 s. `--red`: rc 0, 9 of 9 checks went red.
- Time for each check, measured on one in-process pass: `t_shipped_tick_sweeps_clean` 18.7 s,
  `t_root_removed_when_an_importer_exits` 1.3 s (one child interpreter), `t_relaunch_loop_that_never_leaves_found`
  0.8 s, `t_sweep_is_deterministic` 0.7 s (two sweeps of one regime, which is the minimum for that promise), and
  each of the other six checks 0.5 s or less. The quick grid takes about 60 % of the wall time. That grid is the
  promise under test (shipped code sweeps clean), so its run is not waste.
- Temp folders: `$TMPDIR` holds six `tick_sweep_*` folders, dated 2026-12-15 19:38 to 2026-12-16 09:26. All six
  are older than `b9c18e4e02` (2026-12-16 10:01 PST), which added `atexit` cleanup in `tick_sweep.py`. Three runs
  of this selftest during this read added none (count 6 before and 6 after).

## Findings

- **Wasteful work:** none significant. Every sweep belongs to a named promise. The red mode runs each check once
  with its blind.
- **Growth with no bound:** none. `FAILS` is reset in red mode and the process exits. `TS.TOUCHED` is cleared
  around the world-call check. No file outlives the run (measured above).
- **Dead code, polish, listed, not fixed:** the `finally: shutil.rmtree(TS.ROOT, ignore_errors=True)` in `main()`
  now repeats the `atexit` cleanup that `tick_sweep.py:39` registers at import. The repeat costs one rmtree of a
  folder that is already gone. Removing it would save no measurable time.
- **Two deciders of one fact:** none found. The list of checks in `main()` and the `RED` list cover different
  sets on purpose (red mode leaves out the determinism and importer checks, because neither has a blind).
- **Requirement that is gone:** none found. Each `_found` check names its measured fault and its fix sha.
- **Stale budget, outside this file, listed:** the door's declared time is `"seconds": 13`
  ("measured 12.9 s") in `Utils.selftest_tick_sweep.py.json`. This read measured 31.7 s wall on this Mac.
  The 13 s is a door budget and is not this file's waste. The read did not measure the time on the Linux door,
  so the figure stays as it is.

## Tests

Before and after (no change): `python3 src/RimMandrake/Utils/selftest_tick_sweep.py` 0 FAIL;
`--red` 9 of 9 red.

## NOT READ

Imported modules (`tick_sweep.py`, `time_budget.py`) were not read again; see the position 199 report.
Wall time on the Linux landing door: COULD NOT LOOK from macOS.
