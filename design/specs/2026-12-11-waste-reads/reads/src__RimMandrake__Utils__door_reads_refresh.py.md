# Whole waste read: door_reads_refresh.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 70.
Read all 475 lines at origin/main `32952255203b3d38a6705982c5f5bcf65962be4c` on 2026-12-16 (Work Desktop, macOS),
by a detached waste worker (clone w6). Source SHA256:
`7c77b050c49ff8dccdbdd80eaf88a9881679fa91c24d74f6a8982a83db61cb2c`. The source's newest commit is
`295d63744ba49a18c82ebecedef55832baf7cb41`.

## Before the read

No reads/ report and no clean code_review record after 2026-12-11 covers this file. The older flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:223` (2026-12-03, a checkout failure hid the last reading) is still
debt. This historical waste read does not clear that flag and does not call the component CLEAN.

## Recurring caller

`src/RimMandrake/Utils/systemd/rm-door-reads-refresh.timer` (OnUnitInactiveSec=5min) runs
`rm-door-reads-refresh.service`, which runs `door_reads_refresh.py run` in `rm-verifier.slice` on Archmagi and
SteveDesktop. `tip_check.py` imports `wait_for_verifier`, `give_way`, `TIP_WAIT_S`, `VERIFIER_LOCK` and
`VERIFIER_MAX_WORKERS`. `preflight.py` imports `tests_of`. So every finding below is on a timer path.

## Findings

No significant waste or rot met the method's evidence bar. Nothing was fixed.

- **The whole-tree read, once per firing, needed (no finding).** `DR.tree_blobs` runs one `git ls-tree -r` of
  origin/main per run. This clone measured 84,505 entries at 214 ms (best of 3, `timeit`). The answer needs the blob
  of every `.py` file that any record read, so the whole tree is the smallest input. The call runs once per run, not
  once per test.
- **The freshness read, twice per run, needed (no finding).** `_states` reads the records of all tests before the
  batches, and reads the records of the todo tests again after the batches (lines 374 and 439). A green run in a
  batch writes a new record, so the second read is the only way to count `made_fresh`. The two reads do not give the
  same answer. The cost of one `_states` read on the live store is COULD NOT LOOK: the store
  `/home/mandrake/rm/door-reads` does not exist on this Mac. The count in the source is one `scandir` and one JSON
  parse per kept record for each test read. This clone's pipeline list holds 585 tests, with 2 live-excluded.
- **Subprocesses per firing (no finding).** Counted in the source: one `git fetch` (three tries only on a ref race),
  two `rev-parse`, at most two `merge-base --is-ancestor`, one `diff --name-only`, one `ls-tree`, one `log` in
  `_coverage`, plus the checkout of `full_head_tree`. None of these runs once per test. The `git log
  last_pass..newest` reads every commit since the last finished pass. This clone measured that command at 53 ms for
  1,000 commits. origin/main had 1,650 commits on 2026-12-15 (PST), so the cost has a bound that is close to linear
  and stays under a second. It is polish only.
- **A load-line stop still fetches (no finding).** When `_load_stop` stops the run, line 260 still runs `git fetch` so
  that `oldest_uncovered` reads origin/main as it is now. This is a promise of the reading, not waste. The unit runs
  bounded (`RM_REFRESH_BOUNDED=1`), and a bounded run never takes this branch.
- **The import cost per firing (polish).** `python3 -X importtime ... show` measured `publish` at 52.6 ms cumulative,
  most of it `sitecustomize` (48.9 ms, from this Mac's environment). The cost is the same for each run and is small
  next to the minutes that a batch takes.
- **Dead code (none).** Each named constant and function has a caller or a test: `take_bounded` from `main`, `_beat` and
  `FETCH_TRIES` from `selftest_publish_small_lane.py`, `TIP_WAIT_LOCK_REL` from `tip_waiting`, `give_way` and
  `wait_for_verifier`. Search: `grep -rlw <name> src infrastructure` for each name.
- **A requirement that is gone (no finding).** `PUBLISH_LEGACY_PIPELINE_SELECTION` is set nowhere on either machine
  (`conversations/2026-12-04-0147-9ecc6950.md:100`). But the page
  `design/specs/2026-12-01-publish-door-delta/boundary.md:61` (legacy_pipeline_selection_can_be_restored) still
  promises the variable as the way back. The variable is a live promise, not a retired one.
- **Two deciders (none).** Freshness is decided only in `door_reads.freshness`. Load is decided only in
  `treecheck_slots.load_over`.
- **Growth with no bound (none in this file).** `state.json` holds `done` (bounded by the test list; it is reset on
  each new tip) and `reds` (pruned to the current tests, line 390). The record store is pruned in `door_reads.keep`,
  which is outside this read.

## Tests

The file has no selftest of its own. Its tests are in the selftests that import it. Run on unchanged origin/main
`3295225520`, with no edit:

- `python3 src/RimMandrake/Utils/selftest_publish_small_lane.py`: all green, 129 s.
- `python3 src/RimMandrake/Utils/selftest_test_budgets.py`: rc 1, 359 s. One red:
  `t_nightly_yields_to_the_machine_line` ("3 ran, 1 at once"). The test is about the nightly, not this file.
  It is pre-existing.
- `python3 src/RimMandrake/Utils/selftest_publish_delta.py`: rc 1, 64 s. The run stopped at
  `t_directory_open_does_not_read_descendants`, which asserts on `door_reads.parse` (the directory-open hook on
  macOS). It is pre-existing on unchanged code. The two refresh tests later in that file (lines 477 and 704) did not
  run.

## NOT READ

- The live record store and the live `state.json` / `reading.json`: COULD NOT LOOK (no `/home/mandrake/rm` on this Mac).
- The live run time per batch and per firing, and the cost of the checkout in `full_head_tree`: COULD NOT LOOK (no
  systemd and no kept trees here). The service file records a measured 1588 s for 26 batches (2026-12-07).
- `publish._run_tree_checks`, `door_reads` and `treecheck_slots` themselves, which have their own queue entries.
