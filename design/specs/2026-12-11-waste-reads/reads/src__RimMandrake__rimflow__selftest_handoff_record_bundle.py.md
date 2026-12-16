# Whole waste read: selftest_handoff_record_bundle.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 262.
Read all 236 lines (12,882 bytes) at origin/main `a536abea1372095bda8fa4b5e6fd7c390df52143` on
2026-12-16 at 10:54 PST. Source SHA256: `1a543c6a2a8f5b6f3b52a89686412c0b28d8ee4546d91403dc0c113850674f6e`.
The newest commit that touched the source is `8cb58acef5`.

## Before the read

The queue entry cites the older flag `infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:51`
(2026-12-07, a host-isolation test fault, fixed in `6d7120c59ce8`). No read report and no clean record
for this source dated after 2026-12-11 was found. The flag stays as debt; this read does not clear it.

## Callers

This file is a selftest. No checked-in timer or service names it (grep of `src/RimMandrake/Utils/systemd`
and `infrastructure/*/` found only `infrastructure/agents/outside_reviewer_log.md`, which is prose).
The queue records `timer_chain: []`. The recurring caller is the landing path: its
`pipeline_tests.d/tests/rimflow.selftest_handoff_record_bundle.py.json` row runs it at `./publish` when one of
seven inputs changes (`work_bundle.py`, `list_dispatch.py`, `handoff_record.py`, `handoff_routes.json`,
`work_router.py`, `codex_lane.py`, `owner_queue.py`). `design/specs/2026-12-11-tests-earn-their-place/tests.tsv`
records 79 tip runs, 0 reds and a 1.71 s median for this test.

## Measurements

- Whole run on the Mac: `/usr/bin/time -l python3 selftest_handoff_record_bundle.py`: 10 of 10 PASS,
  1.09 s real, 0.32 s user, 0.31 s sys, 67.8 MB peak resident memory.
- `python3 -X importtime`: `list_dispatch` costs 39.7 ms cumulative to import and `unittest.mock` 37.9 ms. These are
  the code under test and the mocking library, not waste.
- `cProfile` over `main()`: 0.92 s total. 0.58 s is in 23 `LD.tick` calls, and most of that is the code under
  test reading its control store (`control_settings.setting` 100 calls, 0.44 s; `control.init` 7 times,
  0.33 s, through `seed_fixture_store`). Each scenario's temporary directory makes a new fixture store, so the seven
  `init` calls are the isolation that the 2026-12-07 flag asked for. Speeding up the store is the work of those
  modules and outside this file.

## Findings

- **Wasteful work:** none significant. The test makes no subprocess calls, and no store is read more than once
  for one answer outside the code under test. With 1.09 s on the landing path, no change is worth the touch (Test 1).
- **Growth with no bound:** none. All writes go into `tempfile.TemporaryDirectory()`, which is deleted after each check.
- **Dead code:** none. All ten `t_` functions are called from `main()` (each name has 2 occurrences: the definition
  and the call). All imports are used. The `seat` and `mod` parameters of the fake `launch` are not used, but the fake
  must accept the signature that `list_dispatch` calls with, so they are not dead.
- **Two deciders of one fact:** none. The test asserts on `HR.state`, `HR.inbox` and `LD.router_alarm_answers` and does
  not compute a verdict of its own.
- **A requirement that is gone:** none found. `RM_HOST="archmagi"` and the `SteveDesktop` alternate-host case serve
  hosts that are still in use (the 2026-12-07 flag).

No code change. Fixes: none.

## Tests

`python3 src/RimMandrake/rimflow/selftest_handoff_record_bundle.py`: 10 of 10 PASS at the start. The source did
not change, so there was no second run.

## NOT READ

- The run cost on SteveDesktop, where `./publish` usually runs: COULD NOT LOOK from this Mac. The 1.71 s median
  in `tests.tsv` is the only reading there.
- The code under test (`work_bundle.py`, `list_dispatch.py`, `handoff_record.py`, `control_settings.py`) was profiled
  only as far as this test's calls reach it. It was not read for waste here.
