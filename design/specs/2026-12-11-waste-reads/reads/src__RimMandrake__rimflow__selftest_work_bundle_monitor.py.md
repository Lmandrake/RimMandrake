# Whole waste read: selftest_work_bundle_monitor.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 195.
Read all 847 lines (53,334 bytes) at origin/main `da1d17a6eabf7fc53718ff54dfb351d851afa03f` on 2026-12-16, by
detached waste worker w10 on the Work Desktop (macOS). Source SHA256:
`703c98d805017d0403451247bb6d03f4e8f482cee80b523867ba55d4b882405d`.

## Before the read

No report under `reads/` covered this file. The newest clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1518` (2026-12-06, before the 2026-12-11 rule date), so the
read was owed. The 2026-11-28 flag in `infrastructure/state/code_review/flags/BENCH.jsonl` was unflagged on 2026-12-04.
The source's newest commit is `cc843cb9bc`.

## Callers

The file is a selftest, not a timer component. It runs:
- at `./publish` and in stage checks, when a change touches one of the inputs that
  `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_work_bundle_monitor.py.json` declares
  (`work_bundle_monitor*`, its boundary page, `contracts/blind*.py`, `delegated_digest.py`, `maturation_now.py`,
  `role_launch.py`). The declaration names no wildcard over the whole tree;
- in the nightly run through `src/RimMandrake/Utils/run_selftests.py`.
The component under test, `work_bundle_monitor.py`, is the one the daily timer `rm-work-bundle-monitor.service` runs.
That file had its own read (`reads/src__RimMandrake__rimflow__work_bundle_monitor.py.md`). This read covers only the
selftest.

## Measurements

- **Wall time.** `/usr/bin/time -p python3 src/RimMandrake/rimflow/selftest_work_bundle_monitor.py`: real 1.78 s,
  user 0.33 s, sys 0.34 s, rc 0, `PASS (0 failed)`, 32 test functions. `python3 -X importtime`: the largest import is
  `contracts.blind` at 0.53 s cumulative, most of it pydantic. The two digest tests need that module. The one real
  subprocess path is `M.polish_probe()` (git init and two commits in a throwaway repo, removed in `finally`). The test
  needs that path, because it is the only case that shows the real commit reader sees a planted commit.
- **Model calls.** 0. Every judge and report call goes through an injected `caller` or `runner`. `measure` is called
  with `transcripts=False`, and transcript reads use a planted `projects` folder.
- **Disk left behind.** The module-level `tempfile.mkdtemp(prefix="selftest_wbm_")` is never removed. One direct run
  left 124 KB (`du -sk`). Under `run_selftests.py`, `_own_tmp`/`_drop_tmp` give each test its own TMPDIR and remove it
  after the run, so a landing or the nightly leaves nothing. Only a hand run leaves the folder. That makes it polish,
  not a Problem. I removed the two folders my own runs left.

## Findings

No significant finding met the evidence bar.

- **Wasteful work**: none. No store is read twice. The planted worlds are built in memory, and `measure` runs once for
  each case it checks. 1.78 s for 32 promises shows no repeated heavy work.
- **Growth with no bound**: none on a landing, launch or timer path (see disk, above).
- **Dead code**: `import time` (line 13) is never used. A search of the file for `time.` matched only
  `M.dt.datetime.fromtimestamp` at line 370. Listed as polish, not fixed: it costs nothing measurable, and a code change
  would owe a fresh read for no gain. All 32 `t_` functions are listed in `main()` (counted with `ast`: 0 missing). All
  helpers have call sites (`_latest` 3, `_col` 7, `_born_world` 10, `_planted_reading` 10).
- **Two deciders of one fact**: none. The test reads the module's own `M.SECTIONS`, `M.NEWEST`, `M.REPORT_TOP`, `M.when`
  and `M.iso` and does not compute them again. One case, `t_report_needs_four_sections`, builds the local date with
  `M.dt...astimezone().strftime` to name the report file. That is a test oracle, not a second decider in shipped code.
- **A requirement that is gone**: none. The `/mnt/d/...` report paths at lines 305, 610 and 687 are fixture input to
  `page_md`, which still turns them into the Windows path. The module keeps that promise for the WSL host, and the
  promise is still live.

## Tests before and after

No code changed. Before the read: `python3 src/RimMandrake/rimflow/selftest_work_bundle_monitor.py` gave
`PASS (0 failed)`. There is no after run, because nothing changed.

## NOT READ

- `work_bundle_monitor.py` itself, beyond `polish_probe` (it has its own read).
- `planted_faults.md` of the boundary folder. The planted-fault mutations were not run again.
- `/usr/bin/time -v` peak memory is not on macOS. Peak RSS: COULD NOT LOOK.
- The nightly's measured time for this test on the WSL host: COULD NOT LOOK from this Mac.
