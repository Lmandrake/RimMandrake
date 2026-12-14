# BOUNDARY: an in-game visit owed a driver

Code: `ingame_testq`, `far_live`, `queued_whole_jobs` and the `games_full` of `decide_ingame` in
`src/RimMandrake/rimflow/maturation_dispatch.py`, `c_maturation`,
`far_run` and `ingame_visit_owed` in `src/RimMandrake/Utils/ops_watch.py`, and the target in
`src/RimMandrake/Utils/ops_watch_rules.json`.
Item: `RIMMANDRAKE_WATCH_INGAME_VISIT_OWED_NO_DRIVER_UNSEEN`.

## ACCEPTS

- **dispatch-and-lock-readings.** The dispatch tick names in-game visits and their running units. The lock query
  `game_lock.py query all --json` on Archmagi gives the current holder and has no release history. A purpose names
  the mod as a whole word, including in an underscore-delimited item id. Systemd gives each named unit's current state.

Over 30 temporary-state reads per case, the maturation collector took 0.03 ms median when quiet,
70.28 ms when waiting (138.92 ms max), and 66.41 ms with an active unit reported by a stub systemctl (101.83 ms max).
The parent took 70.54 ms median on the waiting fixture and 65.17 ms on the active-unit fixture.

## PROMISES

- **only-owed-bridge-checks-wait.** The dispatch reading lists checks in `to_run` with no testq block and no row in
  the current visit. A FAIL row counts as a recorded run. An earlier visit's row leaves the check owed. A held,
  blocked or completed visit, or an empty list of owed bridge checks, reads measured zero `quiet`.
- **either-game-driving-the-mod-is-busy.** A matching driver lock on either Arch game covers that mod. Owed checks
  all covered read measured zero `busy`. A lock for unrelated work leaves the mod uncovered.
- **undriven-clock.** With work still uncovered, the point reads `waiting` and the longest continuous observed
  wait. Each mod and visit starts at zero and keeps its start only from the previous fresh waiting series point.
  A busy, quiet, blind, missing or stale point breaks the wait.
- **live-pipeline-visit-is-busy.** A dispatch-named unit that is still active covers its visit with both locks free.
  The dispatch row names the unit in its live list (an in-game run) or in its waits_on (a run that the visit gate waits
  on: a zero-token certificate rerun or deploy, or a writer of the mod's files that is placed on no mod, such as a fast
  add). Confirmed dead units leave the visit uncovered. An unreadable unit or occupancy reads UNMEASURED.
- **remote-driver-is-busy.** A dispatch-named unit (live list or waits_on) whose run record on this machine puts it on
  another host (`host` set) and still reads `launching` or `running` covers its visit: the dispatch tick named it live
  after reading it through its host (`detached_helper.live_status`), and this machine's systemd never holds it. The
  sense beat runs no ssh. A record that reads an end (a host's end copied back) or names no host leaves the local probe
  to decide, as in `live-pipeline-visit-is-busy`. Why: FlowWorks visit 3 owed 3 bridge checks on 2026-12-10 while its
  driver ran on SteveDesktop from 7:38 PM PST, and the alarm rang "no driver" at 34 min.
- **far-whole-job-is-busy.** A Codex or Gemini whole job that the dispatch tick reads live on another host covers its
  visit: `maturation_dispatch.far_live` writes the row's `far_live` (each live whole-job unit whose codex_lane record
  or fleet row names a host other than the tick's machine), and the alarm counts each unit in it as a driver with no
  local probe. A whole job on the tick's own machine, or one whose record names no host (Archmagi), is probed here as
  in `live-pipeline-visit-is-busy`. Why: GimmeSomeSlack visit 2 owed 20 bridge checks on 2026-12-12 from 3:59 to
  4:39 AM PST while its Codex job `rm-codex-job-a919193d9bf146b797e1cf65a7e4e583` ran on SteveDesktop; whole jobs
  keep no detached run record, so `far_run` read nothing, and the alarm rang "no driver" at 36 min.
- **planned-stop-is-quiet.** A visit whose dispatch row carries a planned stop reads like a held visit: measured zero
  `quiet` when nothing else waits. A planned stop is the pipeline's pause of all or of the mod (`pipeline_paused`,
  klass `planned`) or `pipe off` (klass `held`). Any other stop, an owner card included, still waits. A paused mod
  leaves another mod's wait as it was. Why: FlowWorks visit 15 owed 9 bridge checks from 7:07 to 11:18 AM PST
  2026-11-29 under his PIPELINE PAUSED (all), and the alarm rang at 239 min on a stop that was his order.
- **slot-queue-is-driven.** A visit whose dispatch row reads decision `slots_full` for that visit has a driver: the
  tick holds it for a Claude run slot under the live-run cap (`mod_pipeline.max_live`, or the account manager's load
  cap) and launches it when a slot frees. With nothing else waiting the point reads measured zero `queued`, naming the
  queued mods. A queued mod leaves another mod's wait as it was; a `slots_full` row of another visit leaves the visit
  waiting. A visit starved in the queue stays the no-progress clock's (`visit-stuck-clock` still counts it). Why:
  GimmeSomeSlack, Pyrelands and UtilityCreatures owed bridge checks at `slots_full` on 2026-12-09 (Archmagi load 20.67
  over its 17.5 launch line, cap 0), and this alarm reopened `OPS_INGAME_VISIT_DRIVE_DPOF` once more, 66 notes deep,
  on a true capacity wait that a Work run cannot move.
- **carry-wait-is-driven.** A visit whose dispatch row reads decision `carry_waits` for that visit has a driver: the
  tick's carry step holds its driver waiting (a free game, a switch, the account gate) and carries it on when the wait
  lifts. With nothing else waiting the point reads measured zero `queued`. A `carry_waits` row of another visit leaves
  the visit waiting, and `visit_unfinished` (the Conductor's line) still waits; the no-progress clock still counts.
  Why: DirectSun visit 2's driver continuation found every game held on 2026-12-13 and this alarm rang "no driver"
  (`selftest_ingame_visit_owed.py`, `t_carry_wait_is_driven`).
- **pointer-landing-wait-is-driven.** A visit whose dispatch row reads decision `repairing` with a landing record
  (`landing`, written by `maturation_dispatch.landing_wait`) whose `held` is false has a driver: its form repair run
  ended done, the tip check moves the verified pointer, and the tick launches once the code it runs holds the fix.
  With nothing else waiting the point reads measured zero `queued`, naming the mod. A landing the tick could not read
  (`held` null) or a `repairing` row with no landing record still waits. A pointer that never moves stays the
  no-progress clock's (`visit-stuck-clock` still counts the visit). Why: ExplosiveKnockback visit 1 owed 12 bridge
  checks on 2026-12-11 while the tick waited for the pointer (55c637c1e37b, behind reds on main) to pass the repair's
  fix 1ab9430c639e; the ended repair unit read inactive, and the alarm rang "no driver" at 32 min.
- **game-queue-is-driven.** A visit whose dispatch row reads decision `bridge_held` for that visit, with `games_full`
  naming the games the tick tried and found taken (`decide_ingame` writes it only when it tried at least one game),
  has a driver: the tick launches it when one of those games frees. With nothing else waiting the point reads measured
  zero `queued`, naming the mod. A `bridge_held` row that tried no game (a pinned game that is not this machine's) still
  waits. A game that never frees stays the no-progress clock's (`visit-stuck-clock` still counts the visit). Why:
  ExplosiveKnockback visit 2 (2 checks) and LeaningScrub visit 1 (80 checks) rang "no driver" at 33 and 30 min on
  2026-12-13 while ArchBig, ArchSmall, Steve1 and Steve2 were all held by live runs; two Operations runs found each ring
  a true capacity wait that no Work run could move.
- **queued-whole-job-is-driven.** A dispatch-named unit that is a whole job the lane holds `queued` for a machine with
  room (the row's `whole_queued`, from `maturation_dispatch.queued_whole_jobs`: the codex_lane record reads `queued`,
  and the tick booked the run as `whole-job:<item>` or the record's unit) is driven by the lane, which sends it when a
  host has room; no systemd holds it yet, so it is not probed. With no other named unit the point reads measured zero
  `queued`; another named unit is probed as before, and an active one reads `busy`. A whole job the lane no longer
  holds queued is probed as in `live-pipeline-visit-is-busy`. Why: GimmeSomeSlack visit 3 owed 13 bridge checks on
  2026-12-13 while its steward's Gemini job `RIMMANDRAKE_ROUTE_GIMMESOMESLACK_VISIT_THREE_FAILURES_RUN_TWO` sat
  queued (Archmagi load 20.6 over its 17.5 line, no Gemini sign-in on SteveDesktop); the alarm probed systemd for
  `whole-job:<item>`, read it not found, and called the visit undriven.
- **could-not-look-is-unmeasured.** An incomplete, stale or unreadable dispatch reading, or unreadable lock state
  when work is owed, reads UNMEASURED. The lock and unit queries share one budget (`ops_watch.INGAME_LOCK_QUERY_S`,
  3 s: about 20 times a measured python start of `game_lock.py query all --json`; a 250 ms budget read UNMEASURED
  under load, 2026-12-14) and use only the time left on the sense beat; a query still running at its budget reads
  UNMEASURED.
- **alarm-crosses-and-reopens.** Over 30 minutes raises one fixed alarm. A repeat reopens that item and writes a line
  in the Conductor log, as on the first crossing.

### A visit that makes no progress (`ingame_visit_stuck`, key `maturation.ingame_visit_stuck_h`)

Why: FlowWorks in-game visit 14 opened 4:48 PM PST 2026-11-27 and owed 6 to 8 bridge checks until the evening of
2026-11-28. The no-driver clock above read `busy` every hour or so (a certificate rerun, a fixer run, a lock that
named the mod), so it never passed 30 min until 3:45 PM PST 2026-11-28. The Conductor found the visit by hand at
2:17 PM PST, about 21 h after it opened, with ArchBig and ArchSmall free. Item:
`RIMMANDRAKE_GRILL_OPERATIONS_SEVEN_DAYS_MISSES_AND_FALSE_ALARMS`. The clock lives in `visit_progress.json` beside
`status.json`, so an UNMEASURED pass does not reset it.

- **visit-stuck-clock.** For each open visit with owed bridge checks, the point reads the hours since a check of that
  visit last ran (its `ran_in_visit` list grew, or its owed list got shorter). A run that drives the mod without running
  a check does not restart the clock. A check added to the owed list is no progress. The first sight of a visit starts
  at 0. Over 4 h raises one fixed alarm, `OPS_INGAME_VISIT_NO_PROGRESS`, with a line in the Conductor log. The line:
  a check takes minutes and the longest wait on a live rerun measured 1.5 h (5325 s); visit 14 sat 21 h.
- **visit-stuck-quiet-resets.** A held, blocked or exit-met visit, a visit under a planned stop (`planned-stop-is-quiet`),
  or one with no owed bridge checks, reads measured 0
  `quiet` and forgets its clock. A new visit number starts its own clock.
- **visit-stuck-unmeasured.** A stale or unreadable dispatch reading, a missing visit block or a missing owed-check
  list reads UNMEASURED and leaves the clock as it was. A torn clock file starts the clock again; it never gives an age
  that it did not see.
