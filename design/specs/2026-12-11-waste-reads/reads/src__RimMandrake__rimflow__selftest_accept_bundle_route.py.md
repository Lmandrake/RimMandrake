# Whole waste read: selftest_accept_bundle_route.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 238.
Read all 431 lines (17,449 bytes) at origin/main `496a28854d2358118d0227501db89859c97d1d50` on 2026-12-16
by detached waste worker w2 on the Work Desktop (macOS). Source SHA256:
`8f3950817fc77e6f85081cc9e1d9f8b8f62ac1d6de7af7b83738268a0fae4a74`. No code changed.

## Before the read

The source matched origin/main. Its newest commit was `95d4938dd3` (2026-12-07, "Test that the dispatcher
follows the Codex route for a whole bundle"). The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3682`, dated 2026-12-07, so this read was still owed.
No `reads/` report covered the file.

## Recurring caller

This file is an acceptance test. It has no timer: no `.timer` or `.service` file under
`src/RimMandrake/Utils/systemd` or `infrastructure/` names it. It runs at each landing whose change touches one of
its six declared inputs (`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_accept_bundle_route.py.json`:
`list_dispatch.py`, `work_router.py`, `work_bundle.py`, `codex_lane.py`, `gemini_lane.py`, `whole_jobs.py`).
The dated record gives 131 door runs with a median of 0.73 s
(`design/specs/2026-12-11-tests-earn-their-place/tests.tsv:365`). The landing path counts as a significant caller.

## Measurements

- **Run cost.** `/usr/bin/time -l` measured 1.12 s wall time and a peak RSS of 59 MB. cProfile measured 0.50 s
  inside `main()`, of which 0.38 s was 7 calls of `list_dispatch.tick`. About 0.2 s of the run is module import
  (`maturation_dispatch.py` is 0.15 s of it), which comes from the declared inputs and not from this file.
- **Live-state reads: none.** The sibling `selftest_accept_climb_route.py` replayed the whole live ledger
  (read 222). This file sets no `RIMFLOW_LEDGER`, so the same fault was checked. A wrapper on `model.ledger_files`
  counted 0 calls, and a wrapper on `io.open` counted 0 opens under `infrastructure/`. The only repo files that
  were opened were the fixture `src/RimMandrake/rimflow/fixtures/settings/rimflow/list_dispatch.json` (7 opens,
  one for each `_cfg()`) and `src/RimMandrake/rimflow/roles/list_shape.md` (2 opens).
  The 192 `control.read` calls went to a per-process temp store (`rm-control-selftest-*`, made by
  `control.db_path` because `RM_UNDER_SELFTEST=1`). They did not go to the live control store.
- **Leftover temp folders: none.** The count of `rm-control-selftest-*` and `selftest_accept_bundle_route_*`
  folders in the temp directory was 46 before a run and 46 after it.

No finding is significant. Nothing was fixed.

## Polish (test-only, no recurring cost)

- `_Harness.needs` is appended to (line 194), but no assertion reads it (2 occurrences: definition and append).
  It is left in place as a debugging aid. `plan_rows` is read by one assertion (line 243), so it is live.
- `_cfg()` reads the settings fixture again for each of 7 ticks. The cost is below the profile's resolution,
  so the read is not worth a change.

## Tests before and after

`python3 src/RimMandrake/rimflow/selftest_accept_bundle_route.py`: 6 of 6 passed. No change was made, so no
second run was owed.

## Other categories and unknowns

No unbounded-growth, dead-code, duplicate-decider or stale-requirement finding met the evidence bar.
NOT READ: the six input modules themselves. Each has its own queue entry.
Linux timing was not measured on the Desktop seat or on Archmagi (COULD NOT LOOK from macOS).
The door-run count is from the 2026-12-11 record and is not a fresh measurement.
