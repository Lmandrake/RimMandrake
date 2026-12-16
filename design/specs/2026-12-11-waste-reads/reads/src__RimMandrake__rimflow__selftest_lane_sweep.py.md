# Whole waste read: selftest_lane_sweep.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 270.
Read all 241 lines (12,125 bytes) at origin/main `777b1cf88f78eab1028d2e8dd6ae5e988d023c0f` on
2026-12-16, on the Work Desktop (macOS). Source SHA256:
`f8bd614b44badf9b97a2dc025cd79ec99df1ad90492007021ce364e744a685b2`.

## Before the read

The source matched origin/main (also unchanged at `e22bac76bc015207c96bcc733d500f0be5c16fd9` when this report
was written); its newest commit was `76df9cbe7b` (unwritable memory directory fallback test). The newest clean
record for this path is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`, cleanCount 6, dated
2026-12-10, before the 2026-12-11 rule date. No `reads/` report covered this file, so the read was owed.

## Recurring caller

No `.timer` or `.service` file names this selftest. Its recurring callers are the landing (`./publish` runs it
whenever an input declared in `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_lane_sweep.py.json`
changes: `lane_sweep.py`, `list_dispatch.py`, `work_bundle.py`, `left_open_continue.py`, `conductor_stops.py`,
`model.py`, `detached_helper.py` and the boundary page) and the tip check on Linux hosts (the ledger note in
`infrastructure/state/ledger/events/BENCH.jsonl` of 2026-12-09 records `rm-tip-check` waiting on this selftest).
Waste here is therefore paid on many landings.

## Measurements

- Whole selftest under `/usr/bin/time -l` with a spy on `lane_sweep.run_regime`: 56.3 s wall, 11.7 s user,
  22.3 s sys, 61 MB max RSS; ALL PASS. The budget record (22 s) was measured on Archmagi (Linux, `/dev/shm`).
- `run_regime` calls in one selftest: 20 total, 18 distinct (regime, plant, ticks) keys. The full sweep's
  ten shipped regimes at 144 ticks are run once each and shared through `lane_sweep._MEMO` by the six `found`
  tests, `t_bundle_member_rightly_left_open_restarts_found`, `t_live_bundle_with_no_run_found` and
  `t_shipped_code_sweeps_clean`. Each of the six plants runs once. The only repeats are three `('idle', None, 2)`
  runs in `t_sweep_keeps_its_stores_in_memory`: each is a different memory-folder case (writable, unwritable,
  missing), so the work differs by design and costs two ticks each. `('block', None, 10)` in
  `t_sweep_uses_fixture_readings` runs under mocks and must not share the memo.

## Findings

- **Wasteful work: none significant.** The selftest does not repeat any regime run whose answer is shared; the memo
  already removes the repeats the tests would otherwise make (the six `found` tests each re-ask the shipped regime).
  The time is spent inside `list_dispatch.tick`, already measured and listed in
  `design/specs/2026-12-11-waste-reads/reads/src__RimMandrake__rimflow__lane_sweep.py.md` (16,297 control-store
  connections per full sweep); changing that would change what the check reads, so it is not this file's fix.
- **Growth with no bound: none.** The selftest writes only in `tempfile.TemporaryDirectory()` folders and the
  regime folders that `run_regime` removes; `t_sweep_keeps_its_stores_in_memory` asserts the removal.
- **Dead code: none.** Every helper (`chk`, `LS`, `seen`, `found`) and every import (`handoff_record`, `probe_result.empty`,
  the five mocked modules) has a reader in the file; all nine `t_` functions are in `main`'s list.
- **Two deciders, retired requirement: none found.** The plants reproduce old code on purpose.
- **macOS sys share, polish.** 22.3 s of sys time comes from the temp-dir fallback (no `/dev/shm` on macOS), as the
  `lane_sweep.py` read records. Landings that carry the budget run on Linux.

## Tests

`python3 src/RimMandrake/rimflow/selftest_lane_sweep.py` (via the counting wrapper): ALL PASS, 54.96 s elapsed,
33.91 s CPU as the selftest prints. No code changed, so there is no before and after.

## NOT READ

The Linux wall time on the landing hosts was not measured here (COULD NOT LOOK: macOS has no `/dev/shm` and no
systemd). How often the declared inputs change per day, and so how many landings run this selftest per day, was not
measured. The code it drives (`lane_sweep.py`, `list_dispatch.py` and others) was not re-read; it has its own reads.
