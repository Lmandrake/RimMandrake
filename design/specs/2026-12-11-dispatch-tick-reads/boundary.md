# BOUNDARY: What the Dispatch tick reads, and reads once (`tick_reads.py`, the tick's shared reads), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/tick_reads.py` (the instrument), `src/RimMandrake/rimflow/tick_scope.py` (the tick's
shared reads and the kept values across ticks), and the calls into them from `src/RimMandrake/rimflow/model.py`
(`read`, `read_clone`, `replay`), `src/RimMandrake/rimflow/maturation.py` (`ledger_ended`, `ledger_items_caused_by`,
`ledger_needs`, `ledger_homes`, `ledger_caused_by`, `ledger_fold_ended`), `src/RimMandrake/Utils/maturation_now.py`
(`gather(tick=True)`) and `src/RimMandrake/rimflow/maturation_dispatch.py` (`tick`, `gather`). Tests:
`src/RimMandrake/rimflow/selftest_tick_reads.py`.

Item (direct line): `RIMMANDRAKE_DISPATCHER_TICK_READ_THE_HISTORY_ONCE_A_TICK_AND`. The user, 2026-12-11: "Do a deep
dive in the dispatcher. Why in the world does it take 1GB of memory to do that job?"

Offline simulation: **yes**. The ledger questions, the shared read and replay, and the kept values are pure functions of
files: a throwaway ledger (synthetic events, or a frozen copy of the real ledger given with `--ledger`) decides every
branch with no live system, game, unit or model. The instrument itself runs a real dry tick and is read by hand; its
accounting (`Reads`) is tested offline.

## What was measured (Archmagi, a dry tick of origin/main 6d02cab88dc in a slim scratch clone, 2026-12-11 7:0x AM PST)

`python3 src/RimMandrake/rimflow/tick_reads.py`: wall 107.5 s warm (155.3 s on the first, cold run), peak traced
417.6 MB, 2,060 MB opened over 14,644 paths, 8 whole-ledger scans (the most-opened ledger file 24 times),
`model.replay` 5 calls (13.9 s), `model.read` and `model.read_clone` 5 calls. Of the wall, `maturation_dispatch.gather`
took 91.5 s: `maturation_now.gather` 42.2 s (of it the status page's trend 10.7 s, its restricted section 12.3 s, the
ledger read 9.8 s) and `add_ingame` 35.5 s (of it the small list's mod scan, 1,893 About.xml files, 13.9 s).

## ACCEPTS (the only inputs this is built for)

- **The repo root of a clone** whose `infrastructure/state/ledger/` holds the frozen `events.jsonl` and the per-seat
  shards under `events/`, as `model.ledger_files()` lists them.
- **A dispatcher state directory** (`maturation_dispatch.sdir()`) that a dry tick reads and never writes.

## DOES NOT SURVIVE (not promised)

- **A ledger file edited in place by hand between two reads of one tick.** Inside one tick the ledger is read once, at
  its first question; an edit made during the tick is seen by the next tick, not this one. The shards are append-only
  (`ledger_lint.py` refuses any other edit at landing).
- **The instrument's wall under the tracemalloc pass.** Tracing slows the tick; the wall reported is the untraced
  pass's.

## LIMITS

- No new time limit, retry count or spend cap. The instrument runs its two passes with no time limit: a hung dry tick
  is seen by the person who runs it and stopped by hand.

## PROMISES (each one is owed a test of the same name)

- **instrument-counts-opens-and-scans.** `tick_reads.Reads.hook`, fed the interpreter's `open` audit events, counts each
  path opened for reading once per open and adds its size at that moment; an open for writing or appending is not
  counted. `Reads.ledger(files)` gives the count of whole-ledger scans as the opens of the least-opened ledger file.
- **ledger-questions-from-one-index.** (PLANNED: RIMMANDRAKE_DISPATCHER_TICK_READ_THE_HISTORY_ONCE_A_TICK_AND) Inside a
  tick scope, `maturation.ledger_ended`, `ledger_items_caused_by`, `ledger_needs`, `ledger_homes` and
  `ledger_caused_by` give the same answers as the line scans they replace, for any set of ids, from one pass over the
  shards.
- **ledger-read-and-replayed-once.** (PLANNED: RIMMANDRAKE_DISPATCHER_TICK_READ_THE_HISTORY_ONCE_A_TICK_AND) Inside a tick
  scope, `model.read()` and `model.read_clone()` of the clone's own ledger parse its files once, and `model.replay` of
  that same event list folds once; each answer equals what the reads outside a scope give. Outside a scope nothing is
  kept.
- **kept-value-checked-against-its-source.** (PLANNED: RIMMANDRAKE_DISPATCHER_TICK_READ_THE_HISTORY_ONCE_A_TICK_AND) A
  value kept across ticks carries the size and modification time of every file it was made from; a file whose size
  or time changed makes the value again, and a value whose source cannot be checked is made again, never trusted.
- **tick-decisions-unchanged.** (PLANNED: RIMMANDRAKE_DISPATCHER_TICK_READ_THE_HISTORY_ONCE_A_TICK_AND) On recorded
  inputs, the tick's `decisions` and `launched` are the same with the shared reads as without them.
