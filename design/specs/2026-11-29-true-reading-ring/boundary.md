# BOUNDARY: a ring that was a true reading is no death of the fix, Design Version 0.2.0

Code: `src/RimMandrake/rimflow/model.py` (`guard_owed`, `ring_unclear`, `_take_back_true_rings`, `as_true_reading`, the
`ringClass` field of `close`, and the `ring_clear`, `open_deaths` and `settled_deaths` counts that `live`, `note`,
`guard` and each way to done keep) and `src/RimMandrake/rimflow/cli.py` (`close --ring-class`, `_true_reading_gate`).
Item: `RIMMANDRAKE_COUNT_TRUE_ALARM_RING_NOT_AS_DEAD_FIX`, written 2026-11-29. The close gate counted every ring of an
alarm item as a death of the fix and asked for a class guard test. The 2026-11-29 ring of
`OPS_SEAT_CLONE_DIRT_RESTORE_VTLF` read real state truly (Conductor work held uncommitted, landed da0b29ebe6): no
guard could fail on it, so a helper run could not close it and routed it to the Conductor.
Version 0.2.0, item `RIMMANDRAKE_CLOSE_CONDITION_ALARM_BY_ITS_READING_GUARD_ASKED_A_TEST`, written 2026-11-30: an alarm on
a condition that comes and goes (`OPS_MACHINE_LOAD_SHED_OVER_LINE_TVCL`, closed true-reading at 08:05Z, rang again at
08:27Z when publishes lifted the load) counted its next ring as a death, so the sweep's `kept` could not put it back and
the lane's `close --no-code` was refused for a guard. A true-reading close settles the item by its reading: no fix
exists to die, so its next ring reopens it and counts no death. A close that names a fix keeps the guard rule.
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
  of real state and not a tool fault: the class is the closer's judgement, recorded on the close for any reader. A tool fault
  classed true-reading then reopens and closes on each ring with no guard, until a close that names a fix ends the
  settlement.
- **a-reader-older-than-the-field.** A clone whose `model.py` predates `ringClass` folds a true-reading close into
  `world.errors` (the guard gate refuses it there) until that clone updates.

## PROMISES (each one is owed a test of the same name)

- **a-true-reading-close-after-a-clear-reading-counts-no-death.** After a clear reading since the newest ring, a close
  with `ringClass: true-reading` reaches done with no guard test, and the deaths of the rings since the debt was last
  settled are taken back. `as_true_reading` gives that view for the cli and leaves the item it read unchanged. The
  close leaves the item settled by its reading (`reading_settled`).
- **a-tool-fault-or-unclassed-ring-still-owes-its-guard.** A close with `ringClass: tool-fault`, or with no class,
  meets the guard gate as before.
- **no-true-reading-close-before-the-alarm-reads-clear.** A true-reading close is refused while no clear reading came
  after the newest ring. A note from a seat other than RUNNER, or a RUNNER note with other text, is no clear reading.
- **only-the-deaths-since-the-debt-was-settled-are-taken-back.** A death settled before (by a recorded guard, or by a
  close that reached done, his word or the Conductor's act included) stays counted and owes nothing new.
- **a-condition-alarm-closed-by-its-reading-reopens-and-closes-on-its-reading.** A ring of an item that a true-reading
  close settled reopens it, counts one outage and no death, and owes no guard. The sweep's `kept` puts it back to done,
  and a close with no ring class closes it (the lane's `close --no-code` when its check holds). Each later ring does
  the same while no fix has closed the item.
- **a-fix-that-died-still-needs-its-guard.** A ring after a close with no ring class or with `tool-fault`, or after
  `implemented` or a pass reached done, is a death of that fix and owes a guard, as before; so is a ring after a fix
  that closed an item which a true-reading close had settled before.
- **an-unknown-ring-class-is-refused.** A `ringClass` outside `true-reading` and `tool-fault` is refused by the fold.
- **the-cli-close-takes-the-class-and-carries-its-evidence.** `rimflow close --ring-class true-reading` needs
  `--evidence` (or `--no-code` words) and a clear reading, and refuses with the path to pass when either is missing;
  with both, it closes a guard-owing alarm item with no guard and records `ringClass` on the event. `--ring-class
  tool-fault` still names `rimflow guard`.

Later lists beside this page: `polish.md` (none yet) and `next_version.md` (none yet).
