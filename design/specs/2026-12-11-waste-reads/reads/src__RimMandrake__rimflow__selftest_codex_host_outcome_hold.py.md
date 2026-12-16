# Whole waste read: selftest_codex_host_outcome_hold.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 344.
Read all 103 lines at origin/main `5d12aad986a3bd97c52e3a337b302b3f7d88904c` on 2026-12-16 (Work Desktop, macOS).
Source SHA256 before: `1b653cbb42d1949782c15bb953b6d8f7301a12ca2fdb73db2d97ec56cca25bc5`; after the repair: `f81d78c026cf166af0f2709c3c005ad372f2058a2a0f2a29401ef6067af6b6a0`.

## Recurring caller

The light pass named the publish door. Confirmed: `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_codex_host_outcome_hold.py.json`
runs this test at `./publish` when `list_effect.py`, `codex_lane.py` or `codex_host.py` changes (declared 1 s).
No timer or import calls it. The file is a selftest, so a finding costs only door time on landings that touch those three inputs.

## Findings

- **Live ledger replayed twice per run, wasteful, fixed.** In the ended-receipt case the tick closes the item and calls
  `list_effect.close_handoff`, which calls `handoff_record.ledger_state` twice (once directly, once in `normalise`).
  Each call replays the whole real ledger (`model.replay`). cProfile: 5.81 s of 6.10 s in `close_handoff`. The write is then
  refused because the test item is in no ledger (`handoff_failed: ticket ... is not in the ledger`), so the
  replay buys nothing. The closing record is `list_effect`'s promise and is tested in `selftest_handoff_record_close_dispatch.py`
  and `selftest_list_effect.py`. The fixture now patches `close_handoff` (as `selftest_list_effect.py` does).
  New test `t_the_close_replays_no_live_ledger` failed on the old code ("replayed the live ledger 2 times") and passes now.
  Wall time (`/usr/bin/time -p`, 3 runs): before 3.38 / 4.07 / 3.23 s; after 0.39 / 0.25 / 0.29 s.
  The decisions the test asserts (`run_live`, `closed_by_check`, `blind`) are unchanged.
- **Reads the live checkout's ledger from a test, rot, fixed by the same change.** The result of the old run depended on the size
  of the real ledger, and the handoff write was saved from the live journal only by a refusal. Both are gone.

No dead code, second decider or retired requirement was found. All four cases are distinct.

## Tests

Before: 3/3 PASS (3.2–4.1 s). After: 4/4 PASS (0.25–0.39 s). `selftest_list_effect.py` ALL PASS;
`selftest_handoff_record_close_dispatch.py` PASS.

## NOT READ

The three input modules were not read in full; only `list_effect.close_handoff` and `handoff_record.ledger_state` were read
to trace the cost. The door time on the WSL/Steve hosts was not measured (only on the Work Desktop).
