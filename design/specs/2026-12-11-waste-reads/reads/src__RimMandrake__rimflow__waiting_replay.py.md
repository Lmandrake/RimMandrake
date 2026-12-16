# Whole waste read: waiting_replay.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 165.
Read all 98 lines (5,728 bytes) at origin/main `18efc298ea34eaff02be6376f7bc925047c09ebd` on
2026-12-16 on the Work Desktop (macOS). Source SHA256:
`d4cbf5547910f811eccc6cbd1f0ddfd7345e6f02e0eb4524579b6a9349b4f3f0`.

## Before the read

The newest review record was the flag at `infrastructure/state/code_review/flags/BENCH.jsonl:616`
(2026-12-10, on these same bytes). No read report or clean record dated after 2026-12-11 covered the file.
The source's newest commit was `e59322951b`.

## Callers

- `work_router.replay()` (`src/RimMandrake/rimflow/work_router.py:2775`) imports this module lazily, only when
  the fixture's schema is `waiting-starts/1`. `replay()` is reached only by the manual `work_router.py replay
  [fixture]` subcommand. A grep of `src/` and `infrastructure/` for `.service`, `.timer`, `.sh` and `.py` callers of
  that subcommand found none. Importing `work_router` leaves `waiting_replay` unloaded (measured: `False`).
- `src/RimMandrake/rimflow/selftest_waiting_starts.py` (lines 25, 95, 317).

The queue's static timer chain (`rm-clone-return.timer` → `detached_helper.py` → `work_router.py` →
this file) is a may-run path through the module import only; the replay branch is not on any timer, landing,
launch or loop path. No finding here can be significant under the method.

## Measured findings

Measured on the checked-in fixture `design/specs/2026-12-10-who-starts-next/dec9-dec10.json`
(200 load readings, 149 requests, 19 judge refusals) with the fixture's own proposal policy:

- `replay` ran in 0.33 s with 200 calls to `work_router.plan` (one per reading, as the docstring promises).
  The inner loop over `pending` rebuilds the offer list per reading; at this fixture size that is bounded and
  cheap. **Polish, listed, not fixed** (manual diagnostic only).
- `freeze_replay` ran in under 0.01 s with 126 calls to `waiting_starts.maintain`. No repeated work found.
- `freeze_replay` is run inside `replay` and separately by the selftest, so the selftest computes it twice;
  the second run is a deliberate direct check. Not waste.

Dead code: none (every function has a caller). Duplicate decider: none; ranking comes from `waiting_starts.rank`
and the plan from `work_router.plan`. Growth with no bound: none (pure offline function over one fixture).
Retired requirement: none found; `design/specs/2026-12-10-who-starts-next/replay.md` still describes this replay.

## Tests

`python3 src/RimMandrake/rimflow/selftest_waiting_starts.py`: `PASS: 29` before the read. No code changed, so
no after-run was owed. Result of the replay on the fixture: `acceptance` true, judge wait 1193 s.

## NOT READ

The Steve/Arch production behaviour of `work_router.plan` and `waiting_starts.maintain` (only exercised offline
through this module). Whether anyone runs `work_router.py replay` by hand, and how often: COULD NOT LOOK
(no shell history records were read). The `rm-clone-return` timer itself was not run (macOS has no systemd).
The older flag at `flags/BENCH.jsonl:616` stays debt; this waste read neither clears it nor declares the file CLEAN.
