# BOUNDARY: a ring that was a true reading is no death of the fix, Design Version 0.7.0

Code: `src/RimMandrake/rimflow/model.py` (`guard_owed`, `ring_unclear`, `_take_back_true_rings`, `as_true_reading`, the
`ringClass` field of `close`, `SWEEP_RING`, and the `ring_clear`, `ring_clear_note`, `ring_kept`, `ring_other`,
`open_deaths` and `settled_deaths` fields that `live`, `note`, `guard` and each way to done keep),
`src/RimMandrake/rimflow/cli.py` (`close --ring-class`, `_true_reading_gate`, `live --by`), the live sweep's tag on
its readings (`src/RimMandrake/Utils/deadman_check.py`, `live_filer`), and the ticket lane's close of an alarm item:
`src/RimMandrake/rimflow/list_dispatch.py` (`alarm_facts`, `ALARM_REFUSAL`, `ALARM_CLEAR_TELL_S`, `ALARM_ONCE_LINE`,
`_alarm_clear_close`, `mod_alarm_closes`, the `alarm_clear` row of `listed`, the `alarm_clear_wait` branch of `_decide` and the ring class
and clear-reading evidence in `execute`) and `src/RimMandrake/rimflow/list_effect.py` (`close_item`'s `ring_class`
and `live`).
Item: `RIMMANDRAKE_COUNT_TRUE_ALARM_RING_NOT_AS_DEAD_FIX`, written 2026-11-29. The close gate counted every ring of an
alarm item as a death of the fix and asked for a class guard test. The 2026-11-29 ring of
`OPS_SEAT_CLONE_DIRT_RESTORE_VTLF` read real state truly (Conductor work held uncommitted, landed da0b29ebe6): no
guard could fail on it, so a helper run could not close it and routed it to the Conductor.
Version 0.2.0, item `RIMMANDRAKE_CLOSE_CONDITION_ALARM_BY_ITS_READING_GUARD_ASKED_A_TEST`, written 2026-11-30: an alarm on
a condition that comes and goes (`OPS_MACHINE_LOAD_SHED_OVER_LINE_TVCL`, closed true-reading at 08:05Z, rang again at
08:27Z when publishes lifted the load) counted its next ring as a death, so the sweep's `kept` could not put it back and
the lane's `close --no-code` was refused for a guard. A true-reading close settles the item by its reading: no fix
exists to die, so its next ring reopens it and counts no death. A close that names a fix keeps the guard rule.
Version 0.3.0, item `RIMMANDRAKE_FIX_ALARM_CLOSE_WAITS_FOR_CLEAR_NOT_CONDUCTOR`, written 2026-12-06:
`OPS_INGAME_VISIT_DRIVE_DPOF` rang truly (Graffiti visit 2, 5 checks owed, no driver). At 22:15Z its check held, the
ticket lane's close was refused for the guard (the fix died 3 times), and the lane raised NEEDS CONDUCTOR; ops_watch
read it clear at 22:35Z and the Conductor closed it by hand `--ring-class true-reading`. The lane now does that close.
Version 0.4.0, item `RIMMANDRAKE_RETRY_ALARM_ITEM_CLOSE_AFTER_ITS_ALARM_READS_CLEAR`, written 2026-12-07:
`OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ` and `OPS_SCRATCH_OUTSIDE_CAP_DRAIN_CLCI_TBVP` rang at 11:28Z, `rm-deadman` wrote
`live --result kept` at 11:34Z (clearing `live_broken`), `list_dispatch` had its close refused at 11:35Z, and ops_watch
noted both clear at 12:25Z; because `alarm_facts` gated `ring_clear` on `live_broken`, both reached the Conductor at
12:45Z. `model.py` now keeps `ring_clear_note` separately from a sweep's `kept`, and `list_dispatch.py` closes with
that clear reading in its evidence even after a sweep `kept`.
Version 0.5.0, item `RIMMANDRAKE_FIND_WHY_CLEARED_ALARM_ITEMS_STAY_READY_FOR_DAYS`, written 2026-12-13: three alarm
items stayed open after their alarm read clear. `OPS_RED_OVERDUE_CHASE_AEUZ_LOAN` (cleared 2026-12-12T13:33Z) had no
outcome check and no split, so the lane gave it no row; `OPS_DESIGNER_UNSTICK_READY_AND_WAITING_GZKV` (cleared
2026-12-10T08:22Z) had no outcome check and a route to the Conductor left from its 2026-11-26 ring, so it read
`routed` for 58 h; the Conductor closed both by hand. `LIVE_RESTORE_RM_POOL_ROOM` was rung by the live sweep (a stale
reading), its check held, and the sweep wrote `kept` 2026-12-13T11:18Z, but the lane waited for an ops_watch note that
ops_watch never writes for a sweep ring, and read `stopped`. The lane now closes a no-check alarm item on its clear
reading, and the live sweep names itself on its readings (`live --by sweep`), so its `kept` clears its own ring.
Version 0.6.0, written 2026-12-21: `OPS_MATURATION_MOD_PAUSED_FYEB_TQUY` was settled by its reading, so no guard gate
refused a plain close, and its outcome check (a selftest of the alarm's line) held while the alarm rang. `list_effect`
and `list_dispatch` closed it 22 times in 4 h, and ops_watch rang it again each time. Both now wait for the clear reading.
Version 0.7.0, item `RIMMANDRAKE_CLOSE_CLEARED_ALARM_ITEM_THAT_READS_WALK_WAIT`, written 2026-12-27:
`SELFTEST_FIX_FLOWWORKS_PIT_DRAW_CENSUS_KFMH` (home Ignition, at his_walk) read clear at 12:28Z and stayed open. The plain
close of `list_effect` was refused for the guard on each beat, and `list_dispatch`, which sends the true-reading close,
read the item `walk_wait` first. Past that row the stop on `mod:Ignition` (every new start) would have held it too.
Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_true_reading_ring.py`. The fold half folds
events into a `model.World`; the cli half writes a temp ledger through the real cli.
This page covers only the ring class; the rest of `model.py` and `cli.py` has its own pages.

## ACCEPTS (the only inputs this is built for)

- **a-close-with-a-ring-class.** A `close` event with `ringClass` set to `true-reading` or `tool-fault`, written by
  `rimflow close --ring-class`, on an item whose promise the sweep reads (`live`).
- **a-clear-reading.** A RUNNER `live --result kept`, or a RUNNER note whose text starts `ops_watch: cleared at`
  (ops_watch writes it when the alarm's reading clears; the tip check writes the same note when its red reads green).
- **a-ring-with-its-writer.** A RUNNER `live --result broken` whose `by` is `sweep` was written by the live sweep
  (`deadman_check.py`); a ring with any other `by`, or none, came from another writer (ops_watch, the tip check, ...).

## DOES NOT SURVIVE (not promised)

- **a-true-ring-of-a-fix-that-really-died.** The lane classes every alarm ring that ops_watch reads clear while the
  check holds as a true reading. A fix that really died and whose alarm cleared by itself closes with no guard
  (the same risk as a-false-class); its next ring reopens it.

- **a-false-class.** The closer names the class. Nothing checks that the cause of the ring was really a true reading
  of real state and not a tool fault: the class is the closer's judgement, recorded on the close for any reader. A tool fault
  classed true-reading then reopens and closes on each ring with no guard, until a close that names a fix ends the
  settlement.
- **an-untagged-sweep-ring.** A sweep ring written before the sweep named itself (`by`, 2026-12-13) reads as another
  writer's ring: the lane waits for an ops_watch note that never comes, then tells the Conductor once.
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
  and a close with no ring class closes it (the lane's `close --no-code` when its check holds and the alarm read clear). Each later ring does
  the same while no fix has closed the item.
- **a-fix-that-died-still-needs-its-guard.** A ring after a close with no ring class or with `tool-fault`, or after
  `implemented` or a pass reached done, is a death of that fix and owes a guard, as before; so is a ring after a fix
  that closed an item which a true-reading close had settled before.
- **an-unknown-ring-class-is-refused.** A `ringClass` outside `true-reading` and `tool-fault` is refused by the fold.
- **the-cli-close-takes-the-class-and-carries-its-evidence.** `rimflow close --ring-class true-reading` needs
  `--evidence` (or `--no-code` words) and a clear reading, and refuses with the path to pass when either is missing;
  with both, it closes a guard-owing alarm item with no guard and records `ringClass` on the event. `--ring-class
  tool-fault` still names `rimflow guard`.
- **the-lane-closes-a-true-alarm-once-ops-watch-clears.** The ticket lane (`list_dispatch.py`) reads an item that an
  alarm rang (`alarm_facts`: a RUNNER `live` broken) whose check holds and whose `rimflow close` was refused for the
  died-N guard, for no clear reading since the newest ring, or (on a `reading_settled` alarm item) for a stale prior
  guard (`is not the test shown failing`). Until ops_watch's cleared note comes after the newest
  ring, the row reads `alarm_clear_wait`: no close, no close-fix run and no Needs Conductor line. Once ops_watch's
  cleared note is on the item (whether or not a sweep `kept` arrived between the ring and the clear note), the lane
  closes it `--ring-class true-reading` carrying the clear reading in its `--no-code` evidence. When the alarm has not
  read clear `ALARM_CLEAR_TELL_S` after the refused close, the row reads `stopped` and rings the Conductor once, saying
  the alarm has not read clear. A true-reading close that the gate refused is not sent again unchanged; any other
  refusal keeps the lane's close-fix route. A sweep's `kept` alone is not this clear reading, except for an outage that
  only the live sweep rang (a-sweep-ring-clears-on-the-sweeps-kept).
- **a-settled-ring-not-yet-clear-gets-no-plain-close.** An open alarm item that a true-reading close settled, whose
  check holds and whose newest ring has no clear reading, gets no close from `list_dispatch` or `list_effect`: the row
  reads `alarm_clear_wait`, with no run and no Needs Conductor line (`settled_ring_waits`; the alarm's own incident tells
  a reader). Once the alarm reads clear, `list_dispatch` closes it `--ring-class true-reading`.
- **the-lane-closes-a-no-check-alarm-once-it-reads-clear.** An open alarm item with no outcome check whose alarm read
  clear since its newest ring gets a lane row (`listed`), past any route left on it. When no run holds it, the lane
  closes it `--ring-class true-reading` once, with the clear reading in its `--no-code` evidence, and with the live line
  `ALARM_ONCE_LINE` when the item holds none. A live run or a live claim on it owns its close; a run that cannot be seen
  holds it too. A true-reading close of the same ring that `rimflow close` refused is not sent again: the row reads
  `stopped` and tells the Conductor once. An alarm item whose ring has no clear reading gets no close.
- **cleared-alarm-closes-past-a-walk-wait.** An open alarm item homed on a mod whose alarm read clear since its newest
  ring, and that has no outcome check or whose check holds, is closed by the lane `--ring-class true-reading`, past the
  mod's walk (`walk_wait`), the mod's own pipeline (`mod_work`) and a stop on the mod (a stop holds new starts, and the
  close starts nothing). The lane's own switches still hold it (its family, the item, the pause). The lane launches no
  run on it: a refused true-reading close reads `stopped` and tells the Conductor once. With no clear reading, or a check
  that fails or could not be read, the item stays the mod's.
- **a-sweep-ring-clears-on-the-sweeps-kept.** The live sweep writes `--by sweep` on each reading. When every ring of an
  outage came from the live sweep, the sweep's `kept` since the newest ring is the clear reading the lane reads
  (`alarm_facts`), and the lane's close carries it as evidence. A ring from another writer in the same outage, not yet
  cleared by an ops_watch note, keeps the sweep's `kept` from counting; a ring of a done item starts a new outage.

Later lists beside this page: `polish.md` (none yet) and `next_version.md` (none yet).
