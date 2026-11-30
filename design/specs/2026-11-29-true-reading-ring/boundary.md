# BOUNDARY: a ring that was a true reading is no death of the fix, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/model.py` (`guard_owed`, `ring_unclear`, `_take_back_true_rings`, `as_true_reading`, the
`ringClass` field of `close`, and the `ring_clear`, `open_deaths` and `settled_deaths` counts that `live`, `note`,
`guard` and each way to done keep) and `src/RimMandrake/rimflow/cli.py` (`close --ring-class`, `_true_reading_gate`).
Item: `RIMMANDRAKE_COUNT_TRUE_ALARM_RING_NOT_AS_DEAD_FIX`, written 2026-11-29. The close gate counted every ring of an
alarm item as a death of the fix and asked for a class guard test. The 2026-11-29 ring of
`OPS_SEAT_CLONE_DIRT_RESTORE_VTLF` read real state truly (Conductor work held uncommitted, landed da0b29ebe6): no
guard could fail on it, so a helper run could not close it and routed it to the Conductor.
Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_true_reading_ring.py`. The fold half folds
events into a `model.World`; the cli half writes a temp ledger through the real cli.
This page covers only the ring class; the rest of `model.py` and `cli.py` has its own pages.

## ACCEPTS (the only inputs this is built for)

- **a-close-with-a-ring-class.** A `close` event with `ringClass` set to `true-reading` or `tool-fault`, written by
  `rimflow close --ring-class`, on an item whose promise the sweep reads (`live`).
- **a-clear-reading.** A RUNNER `live --result kept`, or a RUNNER note whose text starts `ops_watch: cleared at`
  (ops_watch writes it when the alarm's reading clears).

## DOES NOT SURVIVE (not promised)

- **a-false-class.** The closer names the class. Nothing checks that the cause of the ring was really a true reading
  of real state and not a tool fault: the class is the closer's judgement, recorded on the close for any reader.
- **a-reader-older-than-the-field.** A clone whose `model.py` predates `ringClass` folds a true-reading close into
  `world.errors` (the guard gate refuses it there) until that clone updates.

## PROMISES (each one is owed a test of the same name)

- **a-true-reading-close-after-a-clear-reading-counts-no-death.** After a clear reading since the newest ring, a close
  with `ringClass: true-reading` reaches done with no guard test, and the deaths of the rings since the debt was last
  settled are taken back. `as_true_reading` gives that view for the cli and leaves the item it read unchanged.
- **a-tool-fault-or-unclassed-ring-still-owes-its-guard.** A close with `ringClass: tool-fault`, or with no class,
  meets the guard gate as before.
- **no-true-reading-close-before-the-alarm-reads-clear.** A true-reading close is refused while no clear reading came
  after the newest ring. A note from a seat other than RUNNER, or a RUNNER note with other text, is no clear reading.
- **only-the-deaths-since-the-debt-was-settled-are-taken-back.** A death settled before (by a recorded guard, or by a
  close that reached done, his word or the Conductor's act included) stays counted and owes nothing new. The next ring
  after a true-reading close is a death again and owes a guard.
- **an-unknown-ring-class-is-refused.** A `ringClass` outside `true-reading` and `tool-fault` is refused by the fold.
- **the-cli-close-takes-the-class-and-carries-its-evidence.** `rimflow close --ring-class true-reading` needs
  `--evidence` (or `--no-code` words) and a clear reading, and refuses with the path to pass when either is missing;
  with both, it closes a guard-owing alarm item with no guard and records `ringClass` on the event. `--ring-class
  tool-fault` still names `rimflow guard`.

Later lists beside this page: `polish.md` (none yet) and `next_version.md` (none yet).
