# Whole waste read: test_budget.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 55.
Read all 668 lines (32,387 bytes) at origin/main `74533aa6292eb8681ffac203d05405fb2866964a` on
2026-12-16 between 07:28 and 07:41 PST, by detached waste worker w7 on the Work Desktop (macOS). Source SHA256:
`71463425fd02d85bf4c5b0f9bb67436a7c0ead1a3445d7aa0fec2e548b8c409b`; newest source commit
`cd88ea05493061aac6e4a1babbf2636cbdefe144` (2026-12-15).

## Before the read

No reads/ report covered this file. The code_review shards hold no clean record of `test_budget.py` itself dated after
2026-12-11 (the clean records found are of `selftest_test_budgets.py` and the pipeline rows, all 2026-12-05). The queue's
historical record is the flag `infrastructure/state/code_review/flags/BENCH.jsonl:353` (2026-12-04); this read neither
clears that flag nor declares the component CLEAN.

## Recurring callers

- `publish.py::door_budget` and `_budgeted_checks` (every `./publish`): `budget_on`, `tip_reds`, `record`, `tail_s`,
  `near_the_change`, `landing_selection`, `workers_now`, `fit`. The queue's static timer chain reaches the door through
  `rm-clone-return.timer` -> `detached_helper.py` -> `guiding_prose.py` -> `publish.py`.
- `tip_check.py` (rm-tip-check.timer): `landing_selection`, `note_landing_left`, `record`, `fit`, `order`, `workers_now`.
- `run_selftests.py` nightly (rm-selftests-nightly): `setting`, `record`, `nightly_plan`, `read_landing_left`,
  `settle_landing_left`, `write_nightly_record`, `read_left_out`, `write_left_out`.
- `door_reads_refresh.py`, `verified_pointer.py` (`POINTER_FRESH_S`), `pointer_pull.py`, `maturation_now.py`
  (`door_time_line`, page render).

## Measured findings

Measurements ran on this clone with the Desktop's own door timing log
`/Users/mandrake/ClaudeWork/logs/rimmandrake/publish_door.jsonl` (140 lines, 303,705 bytes) and an empty RM root.

- **The record is re-read whole on each landing, not wasteful at today's size, listed.** `record()` parses the door
  timing log, the tip record and the nightly record in full on each call, with no bound on the logs. Measured: 0.01 s for
  the 140-line log (172 checks, 50 tails); 0.188 s for a synthetic 10,080-line (21.9 MB) log, 72 copies of the real one.
  Against the door's 120 s budget this is 0.16 % at 72x today's size. The logs are history that `read_door` uses for
  medians and catches; no age limit is invented here. Growth of the logs belongs to their writers
  (`door_timing.py`, `tip_check.py::_append_record`, `write_nightly_record`), not this reader. Live tip and nightly record
  sizes: COULD NOT LOOK (they live under `/home/mandrake/rm` on the Linux machines; that path does not exist on this Mac).
- **`near_the_change` reads each selected test's file once, measured, not wasteful.** On the 585 checked-in pipeline rows
  with two changed `.py` paths: 534 file opens (one per `.py` test not matched by its row), 113 near, 0.259 s. Each file
  is read once; the stem prefilter skips the import parse for files that cannot match. Matches the docstring's 0.3 s.
- **`typical_s` recomputes every median on each call, polish.** `fit`, `order` and `nightly_plan` each call it once per
  call, and `fit` calls `order` (two computations per `fit`). Measured 0.05 ms for 172 checks. Polish, not significant.
- **`settle_landing_left` builds `set(ran)` once per left entry, polish.** `rest = {... if t not in set(ran)}` rebuilds
  the set inside the comprehension: 1,000 entries x 1,000 ran took 8.1 ms (once a night). Polish, not significant.

No dead code: every public function and constant has a live caller outside its selftests (`row_file` is reached through
`earns_a_place`; `TIP_READING_REL` through `_tip_part`). No two deciders of one fact found: the budget setting is read only
by `setting()`, the percentile only by `_percentile`. No requirement gone: the page
`design/specs/2026-12-04-test-time-budgets/boundary.md` and `design/specs/2026-12-11-tests-earn-their-place/boundary.md`
still name each promise the code carries.

## Fixes

None. No finding is significant on a timer, landing, launch or loop path at measured sizes.

## Tests

- `python3 src/RimMandrake/Utils/selftest_tests_earn_their_place.py`: RESULT PASS.
- `python3 src/RimMandrake/Utils/selftest_test_budgets.py`: 1 failure on unchanged origin/main,
  `t_nightly_yields_to_the_machine_line` ("a nightly's door checks under the line run beside each other: 3 ran, 1 at
  once"). The case drives `run_selftests.py`'s nightly against the machine line; this Mac's load average was 26.5 on 16
  CPUs during the run, and `workers_now()` here raises `SettingUnreadable` (no control.db on this clone). Pre-existing on
  this machine, not caused by this read; not attributed further (COULD NOT LOOK on a Linux runner from here).

## NOT READ

The live tip-check record, nightly record and landing-left list (Linux RM root only); the import graph of
`run_selftests._IMPORT_DIRS` beyond the measurement above; the callers' own waste (each owes its own read).
