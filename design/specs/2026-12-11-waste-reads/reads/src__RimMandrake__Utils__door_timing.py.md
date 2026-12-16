# Whole waste read: door_timing.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 162.
Read all 146 lines (6,062 bytes) at origin/main `8759904cc6d2e8a5f711d6d67dac7be46a957fa1` on
2026-12-16, by detached waste worker w12 on the Work Desktop (macOS). Source SHA256 before the repair:
`9f563e50e3da488e77f63d3d8fd9ef957f9111b919c9667b4cea1f777c7e7b2d`; after:
`29a26b61b1b4016041cbf8454e993bd57e3c602b5dd380cd15408ee0b9dd6d63`.

## Before the read

The older evidence was the flag at `infrastructure/state/code_review/flags/BENCH.jsonl:222` (2026-12-03,
a closed warning pipe in `finish`). That flag is still debt: this read does not clear it and does not declare the
file CLEAN. The 2026-12-05 clean record at `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:2365` covers
the pipeline-file glob record, not this source. No `reads/` report and no clean record dated after 2026-12-11
covered this file.

## Recurring callers

- The queue's timer chain is `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` →
  `run_speed.py` → this module. When each detached run returns, `run_speed.run_end_step` reaches `log_path` through
  `rows_path()` and `door_log_path()`.
- Every `./publish` goes through `publish.publish()`, which calls `begin`/`finish`. `finish` calls `log_path` once.
- `publish.py` (nightly door), `tip_check.py` and `infrastructure/stevedesktop/rm_ssd/disk_trial.py` call `begin`
  and record checks. They remove their record through `_STACK` and never call `finish`.
- `test_budget.py` and `publish_watchdog.py` call `log_path` for reading.

## Measured findings

- **Repeated storage-helper starts, wasteful, fixed.** Each `log_path` call with no `PUBLISH_TIMING_LOG` started
  a new Python process for `~/dev/Lodestar/bin/lib/agent_storage.py`. One `run_end_step` (the rm-clone-return
  path) asked for the path 6 times: `rows_path` from `write_row`, `read_rows`, `_load_told` and the told-list write,
  plus `door_index`. That made 6 helper starts per returned run. Measured with a counting fake helper
  (`scratch/w12_count.py`, not committed): 6 before, 1 after. One helper start measured 0.117 s on this machine
  (mean of 10). The module comment records a 0.3 s longest run on SteveDesktop's D: drive. The saving is
  about 0.6 s of process starts per returned run here. It is larger on the slow mount.
  Repair: the root is kept in a module list `_ROOT` once it is read. A failed read is not kept, so the next ask tries
  again and raises the same OSError as before. The path returned is unchanged.
  The test `t_the_storage_root_is_read_once_per_process` (in `selftest_publish_small_lane.py`) failed on the old code
  with "the storage helper ran 6 times for 6 asks" and passes on the new code.
  The storage root is fixed for the life of a process: the helper prints a value set per machine.
- **Unbounded log growth, listed, not significant here.** `publish_door.jsonl` on this machine has 461 lines and
  723,426 bytes. 442 of those lines are from 2026-12-16 (the day's fleet load). `run_speed.door_index` reads the
  whole file once per run return; its own comment gives the size as 16 MB on SteveDesktop. This module only
  appends. Any cut or rotation belongs to the readers and to the retention rules. No age limit is invented here.
- **Duplicate record closing, polish, listed.** Three callers (`publish.py` nightly, `tip_check.py`,
  `disk_trial.py`) reach into the private `_STACK` to remove a record without writing it. Three copies of a
  two-line pop. A public `drop(rec)` would remove the private reach, but it does no wasted work. No fix was made.

No dead code was found: every public function has a live caller. No retired requirement and no second decider
of the log path were found (`test_budget.door_log_path` and `run_speed.door_log_path` both delegate to `log_path`).

## Tests

Before the repair, on unchanged origin/main `8759904cc6`: `selftest_run_speed.py` ALL PASS;
`selftest_publish_small_lane.py` all green (27 PASS); `selftest_tests_earn_their_place.py` PASS;
`selftest_test_budgets.py` rc 1, with `t_nightly_yields_to_the_machine_line` failing ("a nightly's door checks under
the line run beside each other: 3 ran, 1 at once"). That failure was already there before the change (a
load-average check on a loaded Mac) and is not caused by this file.
After the repair: the same results, plus the new test PASS (28 PASS in `selftest_publish_small_lane.py`).
`selftest_test_budgets.py` failed the same way.

## NOT READ

- Measurements on SteveDesktop (D: drive helper time, the 16 MB log): COULD NOT LOOK from this Mac.
- Whether `rm-clone-return.timer` is enabled, and how often it fires: COULD NOT LOOK (no systemd on macOS).
- The flagged closed-warning-pipe defect (BENCH.jsonl:222) was not re-judged.
  `t_record_warning_failure_never_escapes` passes.
