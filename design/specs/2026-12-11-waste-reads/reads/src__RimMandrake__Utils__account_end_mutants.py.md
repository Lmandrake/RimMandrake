# Whole waste read: account_end_mutants.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 279.
Read all 132 lines at origin/main `05d1097f3d426132239b85b88f45c5342345e2ae` on 2026-12-16 (Work Desktop, macOS),
by detached waste worker w9. Source SHA256: `51c4ac18ebe0c46c2ed00176a84aae211b9b758431ab739fd70d6b0a7293a67c`.

## Before the read

The newest clean record is `infrastructure/state/code_review/BENCH.jsonl` dated 2026-11-28; the flag in
`infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl` (2026-12-03) is later. No `reads/` report covered
this file. Waste read 92 (`457d2ce5b9`) repaired one drifted anchor here and filed the lesson
`infrastructure/state/lessons/20261216T164307Z-BENCH-account-end-mutants-py-anchors-some.md`. This read
neither clears the flag nor declares the file CLEAN.

## Callers

No recurring caller. `grep -rl account_end_mutants` over `src/RimMandrake/Utils/pipeline_tests.d`,
`src/RimMandrake/Utils/systemd` and `infrastructure/ops*` found nothing (grep exit 1/2, no match). The file is run by
hand when its selftest's promises change (cited in ledger verify events and in
`infrastructure/state/items/closed/RIMMANDRAKE_BURN_TO_LINE_WARNING_SWITCHED_AT_THREE.md`). It is on no timer,
landing or launch path, so no finding here is significant by the method.

## Findings

- **Whole-tree copy per plant, wasteful, listed (not significant: manual path only).** Each `run()` copies all of
  `Utils/`, `rimflow/` and `contracts/` to give one plant a private tree. Measured here: 5,671 files, 78.2 MB,
  11.6 s per copy. One pass is 51 runs (control plus 50 plants): about 3.99 GB written and about 590 s of copy
  time before the 4-thread overlap. The control run took 161.5 s in total, so the copy is about 7% of a run's
  time. A narrower copy would change what the selftest can import, so it is not a small fix; left as is.
- **Anchors on other files' text, rot risk, listed.** 50 plants anchor on literal text in 7 files (5 of them not
  this file's selftest). Measured now: 50 of 50 anchors found exactly once. A drift reads as MISSED with
  "anchor found 0 times", never as a false catch (the harness's design). Already covered by the lesson above.
- **Dead code, duplicate decider, retired requirement: none found.** All seven path names are used by at least one
  plant; the one decider of "caught" is `main`.
- **Growth: none.** Each run's scratch is under its own `mkdtemp` (also its `TMPDIR`) and removed in `finally`.

## Tests

Control: `account_end_mutants.run()` with no plant: rc 0, `selftest_account_end: PASS (0 failed)`, 161.5 s.
Its stderr held `account_end: ledger events not written: ZeroDivisionError: division by zero`, from
`account_actuator.flush_events` inside the copied tree; the selftest still passes. That message belongs to
`account_actuator.py`/`account_end.py`, not this file: NOT READ here.
No code changed, so no before/after selftest pair is owed.

## NOT READ

The full 51-run pass was not run (control plus the 50-anchor count only; the full pass takes 10+ minutes on the
Mac per the lesson). Catch rate today: NOT MEASURED. The ZeroDivisionError above: NOT READ. Disk wear of the
copies on the live machines: COULD NOT LOOK from this Mac clone.
