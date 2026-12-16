# Whole waste read: selftest_dispatch_road_back_hold.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 259.
Read all 237 lines (13,291 bytes) at origin/main `5efca9d3c6112d171290248740990d72f26a9b02` on
2026-12-16, on the Work Desktop (macOS), by detached waste worker w4. Source SHA256 read:
`bae23fb8c3d7ad869927da8621b5bf846283744807c97c38689f42af0e6037a4`; after the fix (255 lines, 14,072 bytes):
`c377da12c3b7a01f1065cdac3bddbad088afc33b12bd49de377ca65d3c99974e`.

## Before the read

The file exists. The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:577`,
2026-12-02. That record is dated before 2026-12-11, so this waste read was still owed. No reads/ report
covered the file. The newest commit on the file was `db6b124a33`.

## Recurring caller

The file is the selftest of `design/specs/2026-11-25-tick-launches-road-back-hold/boundary.md`
(`src/RimMandrake/Utils/boundary_pages.d/2026-11-25-tick-launches-road-back-hold.boundary.md.json`). It is
registered in `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_dispatch_road_back_hold.py.json`
(declared 1 s; inputs include `maturation.py`, `maturation_dispatch.py`, `maturation_autonomy.py` and `work_bundle.py`).
A landing (`./publish`) therefore runs it whenever one of those large, often-changed files changes. No `.timer` or
`.service` file names the selftest. The landing is the significant path.

## Measured finding

- **Wasteful work, fixed: the selftest replayed the clone's whole real ledger.** The docstring promises "every
  file is in a temp root". But `tick()` passed no `cannot_start` reader to `maturation_dispatch.pilot_holders`, so
  `pilot_holders` built `AUT.cannot_start_reader(now)`. On the first launch row, that reader called
  `AUT.ledger_items()` (`model.replay(model.read())` over the clone's ledger: 119,264 events folded, about 120,414
  ledger lines on disk at this sha) and `visit_first.item_switches()` (the clone's live control store). The
  fixture's item ids are in no real ledger, so this reading decided nothing in the test. The one replay was
  2.73 s of a 3.83 s cProfile run (`maturation_autonomy.ledger_items`, 5 calls, of which 1 replayed). It also tied the
  test to the clone's ledger and control store. The fix passes
  `"cannot_start": AUT.cannot_start_reader(NOW, items={}, switches={})` in `tick()`'s fixture, so the reader
  uses the empty temp-world ledger. The code under test is unchanged, and so is the path the reader takes
  through `visit_first.cannot_start`.
  The new test `t_the_tick_reads_no_live_ledger` counts the reads by patching `AUT.ledger_items` and
  `visit_first.item_switches`. On the old fixture it FAILED with `{'ledger': 1, 'switches': 1}`. On the new
  fixture it PASSES with 0 and 0.
  - `/usr/bin/time -l`, three runs each: user CPU went from 1.37 / 1.40 / 1.37 s to 0.13 / 0.12 / 0.14 s.
    Peak RSS went from 269.6 / 269.7 / 269.3 MB to 50.8 / 51.6 / 50.8 MB. Wall time went from
    2.22 / 1.81 / 2.48 s to 1.86 / 1.62 / 0.47 s. Wall time is noisy on this shared machine.
  - cProfile function calls went from 11,892,340 to 269,524.
  - The run makes 3 subprocess starts before and after (git, from `maturation.build_facts` in the one
    `make("whole")` root and the clone).

## Other categories

- **Unbounded growth: none.** All writes are under one `tempfile.mkdtemp` root, which `main` removes in `finally`.
  The env vars `RM_DISPATCHER_STATE` and `RM_WORK_BUNDLE_DIR` point into that root.
- **Dead code: none.** All nine `t_*` functions are in `main`'s list. `check`, `put`, `ev`, `make`, `hold_of`,
  `facts`, `tick` and `ids_of` each have call sites. `hold_of`'s `hasattr(M, "_ts")` guard is polish: `M._ts`
  exists and line 159 calls it unguarded.
- **Two deciders: none.** The file decides nothing. It reads `MD.decide`, `MD.pilot_holders`, `M.build_facts`,
  `WB.resolve` and `WB.holder_bundle`.
- **Stale requirement: none found.** `"road_back_wait" in AUT.WAIT` and the `./pipe bundle` hand route are still
  live in the code under test (the checks pass).

## Tests before and after

`python3 src/RimMandrake/rimflow/selftest_dispatch_road_back_hold.py`: before, PASS (0 failed), 22 checks.
After, PASS (0 failed), 23 checks.

## NOT READ

`maturation_dispatch.pilot_holders`, `maturation_autonomy.cannot_start_reader` and `ledger_items`, and
`visit_first.cannot_start` were read only as far as needed to trace the reads. Their own waste is not judged here.
The landing's real selection of this test (how often `./publish` runs it) was not measured. COULD NOT LOOK:
this clone has no landing history for it.
