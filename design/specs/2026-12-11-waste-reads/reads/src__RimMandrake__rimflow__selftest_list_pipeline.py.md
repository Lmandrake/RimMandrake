# Whole waste read: selftest_list_pipeline.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 253.
Read all 254 lines (14,278 bytes) at origin/main `1f4692712df402aa2b50e795690a1bfad5b48896` on 2026-12-16 by detached waste worker w11
(Work Desktop, macOS). Source SHA256: `73fe77c3930d6ec21697b0d170895c6581ccdcd5937ed2baaaac5fefcbede661`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3330`, 2026-12-06
(cleanCount 2), before the 2026-12-11 rule date, so this read was owed. No reads/ report covered the file.
The source's newest commit was `e1c74bfd6e` (2026-12-06).

## Callers

- The queue entry has an empty `timer_chain`: no checked-in timer or service reaches this file.
- Its one recurring caller is the test-on-touch run at `./publish`
  (`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_list_pipeline.py.json`, declared input
  `design/specs/2026-11-23-list-stage-view/boundary.md`, budget 1 s). `run_selftests.py --only` also runs it by hand.
- Nothing imports it.

## Findings

No significant finding: the file is on no timer, launch or loop path, and each run is short.

- **Wall clock, measured, no finding.** One full run took 0.52 s real (0.17 s user), under its declared 1 s.
- **Disk side effect of the dry tick, measured, no finding.** `t_the_tick_and_the_page_call_it` sets
  `RM_LIST_DISPATCH_DIR` to `/tmp/selftest_list_pipeline_lane` with `setdefault` and runs
  `list_dispatch.tick(..., apply=False)`. After two runs the directory did not exist, `git status` was clean, and
  no file in `/tmp` was newer than a marker made before the run. The test writes nothing.
- **Polish, listed, not fixed.** Because the test uses `setdefault`, a caller whose environment already holds a
  real `RM_LIST_DISPATCH_DIR` points the dry tick at that real directory. The tick is dry, so it changes nothing,
  but the test's isolation then depends on the caller's environment. A plain assignment restored in a `finally`
  would remove that dependence. This change would alter what the check reads, so this read leaves it listed.
- **Polish, listed.** `list_dispatch` is imported inside two tests. The import is cached, so the cost is 0.
- **Dead code, duplicate deciders, retired requirements: none found.** All 14 tests are listed in `main()`, and
  each one exercises a live symbol of `list_pipeline.py` or `list_dispatch.py` (`stage_of`, `facts`, `six`,
  `lane_verdict`, `last_act`, `MOVED_BY`, `STAGES`, `LANE_STALE_S`, `row_stage`, `tick`).
  The source-text check in `t_the_tick_and_the_page_call_it` checks call wiring, not rule prose, so the rule
  against tests that pin prose does not apply to it.
- **Unbounded growth: none.** The test holds no store and appends to nothing.

## Tests

- Before: `python3 src/RimMandrake/rimflow/selftest_list_pipeline.py`: ALL PASS (14), rc 0.
- After: no code changed; the same run gave ALL PASS (14).

## NOT READ

- How often `./publish` runs this test: not measured, because the timing of publish runs is not recorded here.
- The timing of the Linux seats: COULD NOT LOOK from this Mac. Only the Mac run above was measured.
- `list_pipeline.py` and `list_dispatch.py` were not read again. `list_pipeline.py` has its own report in this folder.
