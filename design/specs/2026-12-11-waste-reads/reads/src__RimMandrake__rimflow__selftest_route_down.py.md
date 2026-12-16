# Whole waste read: selftest_route_down.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 230.
Read all 438 lines (20,034 bytes) at origin/main `70f7a09f1c04696bee128644fbdb28554e52f0d5` on
2026-12-16 on the Work Desktop (macOS), by detached waste worker w1. Source SHA256:
`b04e874524cd0e3ad2550ec8f4c97d60cdccb7d4144aa02727e58f4121873a8b`.

## Before the read

The file exists. The old clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3719`
(2026-12-08), with the same SHA256 as the file read here. The queue marks the file unflagged. No `reads/` report and
no clean record after 2026-12-11 covered the file. The newest commit on the file is
`f4f73d7b97f9253c2b331afd0c9629d8e39d7799`.

## Callers

The queue records no timer chain for this file. The callers are:

- `./publish`, through `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_route_down.py.json`
  (budget 30 s; inputs: `control.py`, `control_settings.py`, `gemini_lane.py`, `codex_lane.py`, `work_router.py`,
  `refusal_contract.py`, the route-down boundary page). This is a landing path, run only when one of those inputs changes.
- The nightly, through the same record.
- `boundary_check.py`, through `src/RimMandrake/Utils/boundary_pages.d/2026-12-07-one-decider.route_down_boundary.md.json`.
- No Python module imports it (`grep -rln selftest_route_down src infrastructure`: only the three records above,
  the outside-reviewer log and ledger shards).

## Findings

- **Wall time and memory: no waste.** Measured with `/usr/bin/time -l`: 0.83 s real, 0.24 s user, 0.21 s sys,
  62.4 MB peak RSS, against the 30 s budget. Import of the five modules under test costs about 44 ms
  (`python3 -X importtime`, `work_router` cumulative 43,961 µs). No subprocess is started: every
  `subprocess.CompletedProcess` is a fake runner; no `sleep` appears in the file.
- **Temp-dir growth: none.** One `mkdtemp` at import (`rm-unit-route-down-`), removed in `main`'s `finally`; every
  `_fresh` store sits under it. Measured: 3,387 entries in `$TMPDIR` before a run and 3,386 after (other workers'
  files moved); 0 `rm-unit-route-down-*` folders left.
- **Live-state writes: none.** `RM_CONTROL_DB`, `RM_REFUSAL_DIR`, `RM_DISPATCHER_STATE` and `RM_HANDOFF_JOURNAL`
  point at the temp top before any import; `RM_UNDER_SELFTEST=1` makes `refusal_contract` refuse a live-store write.
- **Dead parameter in a test helper, polish (listed, not fixed).** `_snapshot(offers, *, route_marks=None)` is called
  3 times and no call passes `route_marks`, so the `if route_marks is not None` branch (line 85) never runs. All
  plan tests take marks from the control store through `work_router._active_route_marks`. Similarly `_fresh`
  returns a refusal path that all 11 call sites discard as `_`. Test-helper only, off every recurring path.
- **Two deciders, retired requirement: none found.** All 9 `t_` functions are run by `main`; 8 map to a promise
  of the same name on the boundary page or its STAYS GREEN line, and `t_a_failed_scratch_clone_never_marks_a_route`
  pins real records of 2026-12-02 under `work_failure_never_marks_a_route`.

## Tests

No code changed, so before and after are the same run:
`python3 src/RimMandrake/rimflow/selftest_route_down.py` → `9 of 9 route-down unit tests passed`, rc 0 (two runs).

## NOT READ

The modules under test (`control.py`, `control_settings.py`, `gemini_lane.py`, `codex_lane.py`, `work_router.py`,
`refusal_contract.py`, `stop_hold.py`) and the boundary page text were not read whole; they have their own queue
entries. Run time under `./publish` on the Linux seats was not measured (COULD NOT LOOK from the Mac).
