# Boundary: the idle assets check wakes the Conductor window, Design Version 0.1.0

Item RIMMANDRAKE_BUILD_THE_HALF_HOUR_IDLE_ASSETS_CHECK_THAT_WAKES (a direct line, the owner's order of 2026-12-05).

Code: `src/RimMandrake/rimflow/idle_assets_check.py` (all of it), the finding kind of `post` and `render` in
`src/RimMandrake/rimflow/run_end_wake.py`, the line `_wake_idle` in `src/RimMandrake/rimflow/seat_restart.py`, and the
units `src/RimMandrake/Utils/systemd/rm-idle-assets.service` and `rm-idle-assets.timer`. Tests:
`src/RimMandrake/rimflow/selftest_idle_assets_check.py` (each `t_` function is one promise, by name).

## Why

On 2026-12-05, three prepare-by-hand workers ended between 4:10 PM and 4:43 PM PST with acts for the Conductor: switch
FlowWorks on, lift the game-work pause, decide Graffiti's blind round. The Conductor window had restarted at 4:30 PM. A
fresh window wakes on three things only: his message, the end of a run that it launched (`run_end_wake.py`), and a log
watcher that it arms by hand. Nothing woke it. Archmagi read a load of 9.8 under its line of 21, SteveDesktop ran two
jobs, and the owner saw it first.

## What it reads

The check reads the sources behind `./now`, `list_dispatch.py status`, `./acct status`, `game_lock.py query all` and
`./pipe show`, through their own functions. It parses no printed text.

| source | reader |
|---|---|
| `lane` | the Workshop lane's last applied reading, `list_dispatch/reading.json` (`conductor_stops.reading_path`) |
| `maturation` | the Maturation tick's last reading, `maturation/reading.json` (`maturation_dispatch.sdir`) |
| `switches` | every live switch of the control store (`control.switches`) |
| `readiness`, `end_check` | `pipe_off_end.check`: the newest readiness list of a mod, and an off's end condition |
| `world` | the ledger (`fleet_mods.ledger`) |
| `pauses` | the game-work pause and the code review pause (`list_dispatch._game_pause_setting`, `_pause_setting`) |
| `account` | the lane's account gate (`list_dispatch.account_gate`: the switching plan's drain, then the account pick) |
| `assets` | the machines block of the lane reading (load against each line) and the free games (`game_lock.query_all`) |
| `whole_jobs` | live whole-job runs on Archmagi and SteveDesktop (`whole_jobs.fleet_runs`: `rm-gemini-job-*` and `rm-codex-job-*`, whose `item.txt` names the ticket) |
| `held` | the held reading's one line (`held_idle.summary`): printed before the verdict and kept in the record's `lines`, never a finding; promised on `design/specs/2026-12-13-held-game-use/boundary.md` |

## The finding kinds

A finding is one line. It names the idle thing, the work that waits, and the smallest act.

- `idle_room`: the Workshop lane's own reading says that it holds startable tickets beside a free lane slot for over
  30 minutes (`list_dispatch.idle_room`, block `idle_room` with `n` over 0).
- `idle_owed`: the Maturation tick's reading names a mod whose owed offline build sat idle past its alarm line
  (`idle_owed_mods`).
- `off_end_holds`: a switch of the control layer whose end condition reads true. The Maturation tick lifts such an off
  (`pipe_off_end.sweep`), so a finding that stands for two readings says that the lift did not happen.
- `off_ready`: a switch of the control layer on a mod, with no end condition of its own, while the mod's newest readiness
  list reads READY and no live whole-job run (`rm-gemini-job-*` or `rm-codex-job-*`) holds an open build ticket of that
  mod. When no such run is live and the off was for a move to another provider (Gemini or Codex), the smallest act names
  sending the build to that provider (`work_router.py send ... --provider <provider>`), not `./pipe on`. When the
  whole-job runs cannot be read, the finding stays and says `UNMEASURED`.
- `waits_on_him` (not a finding): an off that would be `off_ready`, but its words name a wait on him (`HIS_WAIT`: an
  interactive design pass, his walk, his pick, his look, a wait on him), and the off carries his words (`said`). No act
  of the Conductor clears it. The reading lists it under `only he can give:` above the verdict; it is never counted, never
  posted to the window, and offers no `./pipe on` (RIMMANDRAKE_IDLE_ASSETS_CHECK_PY_FORM_ERROR_9_27_AM: at 9:27 AM PST
  2026-12-15 the check woke the Conductor to switch ColdStorage on while its off read "needs interactive design pass
  with user").
- `needs_conductor`: a mod that the Maturation tick reads as brought to the Conductor (`needs_conductor`), for example a
  blind round that ended not met.
- `pause_work_ended`: the game-work pause or the code review pause is on, and every ledger item that it waits on is
  closed. A pause waits on an item when the pause's reason names the item's id, or when the item, filed after the pause
  began, says in its title that it comes "before the game-work pause lifts" (or "before the code review pause lifts").
  Only that phrase counts: an item that waits FOR the lift ("ends when the game-work pause lifts",
  RIMMANDRAKE_SWITCH_ON_WRECKED_MACHINES_PARKED_AT_STAGE_THREE) and an item about the pause (a bug in it) are not
  preconditions of the lift (measured on the live ledger, 2026-12-05 about 5:12 PM PST: of 11 titles that name the game-work
  or code review pause, one says "before the game-work pause lifts").
- `owed_fired`: an open owed item of the Conductor (seat BENCH, kind `owed`) whose dated wait has passed.

## ACCEPTS

- **a-source.** Each source is its reader's answer, or `Blind(cause)` when the reader raised, returned nothing, or read a
  reading older than `STALE_S`.
- **a-switch-row.** A row with `scope`, `layer` (`control` or `owner`), `why`, `said`, `extra` (JSON text or None) and
  `act`.
- **a-world.** A ledger world: `items` maps an id to an item with `id`, `title`, `kind`, `owner`, `open`, `state` and
  `wait_until`.
- **a-state-file.** `<dispatcher state>/idle_assets/state.json`, written only by `tick`. A file that cannot be read is
  read as empty: the next reading starts every streak again, and no finding is delivered twice in a row from it because
  a streak needs two readings.

## DOES NOT SURVIVE (not promised)

- **a-window-on-another-machine.** The delivery reaches the Conductor window of the machine that runs the check
  (Archmagi). The timer runs only there. SteveDesktop's own control store and lane are not read.
- **a-reader-that-hangs.** Each reader runs in the process. A reader that hangs holds the tick until the unit's
  `TimeoutStartSec` ends it; the next firing reads again.
- **a-pause-that-names-nothing.** A pause whose reason names no item, and that no item names, has no named reason that
  could end. It is not a finding.

## PROMISES (each one is owed a test of the same name)

- **replay-of-four-forty-five-finds-all-three.** The state of 2026-12-05 4:45 PM PST as a fixture (FlowWorks off on a
  control switch with its readiness list READY, the game-work pause on while the item that named it has closed,
  Graffiti brought to the Conductor at its blind round, the load under the line) gives exactly the findings
  `off_ready` FlowWorks, `pause_work_ended` game and `needs_conductor` Graffiti, each with its smallest act.
- **owner-holds-are-not-findings.** A switch of the owner layer, a mod that an owner-layer switch holds, a lane whose
  tickets all wait on his holds, and a Maturation mod under his hold give no finding.
- **an-account-at-its-leave-line-is-quiet.** When the account gate refuses (every account at its leave line, or the
  switching plan's drain), the check gives no finding and says why in its verdict line.
- **one-reading-alone-delivers-nothing.** A finding seen in one reading is not delivered. The same finding in the next
  reading is delivered once. It is delivered again only after a reading that cleared it and a later pair of readings
  that show it again.
- **a-blind-source-reads-could-not-look.** A source that cannot be read gives a `could not look` line that names the
  source and its cause. With no finding, the verdict is `could not look`, never `nothing found`. A finding whose source
  could not be read in this reading keeps its streak: it is neither cleared nor counted.
- **four-answers-stay-apart.** `read` prints `FOUND n`, `NOTHING FOUND`, `COULD NOT LOOK` or `FAILED` on its last line
  and exits 1, 0, 2 or 3. A check that raises reads `FAILED`, never one of the other three.
- **nothing-found-prints-nothing-to-the-window.** With no finding due, `tick` posts nothing to the window.
- **delivery-uses-the-run-end-wake.** A due finding is posted through `run_end_wake.post` with kind `idle_assets`, and
  `run_end_wake.render` shows it under its own head, not as a run that ended. A post that finds no live window marks
  nothing delivered, so the next reading tries again.
- **restart-wake-shows-the-findings.** `seat_restart.py wake` prints one line: the findings of the last reading, or
  `nothing found`, or `could not look`, with the time of that reading, and `STALE` when the reading is older than one
  hour.
- **a-live-whole-job-silences-off-ready.** An off mod whose open build ticket is held by a live `rm-gemini-job-*` or
  `rm-codex-job-*` whole-job run gives no `off_ready` finding. A finished run, an unrelated pipeline run, or a run on a
  closed build ticket does not silence it. When no live run holds the build ticket and the off moved the build to another
  provider, the smallest act names sending the build to that provider, not `./pipe on`. A reading that could not look
  at the runs keeps the finding and says `UNMEASURED`.
- **a-past-version-convergence-gives-no-finding.** A convergence reading whose Stage 3 rounds are from a past version
  (before the current version opened in `version/stage_record.json`) gives no `needs_conductor` finding. A current-version
  diverging reading still produces a finding keyed to the mod name, and an owner hold on that mod silences it.

- **an-off-that-waits-on-him-is-not-off-ready.** The ColdStorage off of 2026-12-15 (his words "needs interactive design
  pass with user", readiness READY) gives no `off_ready` finding and one `only he can give:` line; offs whose words name
  his walk or his pick do the same. The offs of 2026-12-14 ("please stop the mods that are currently just flailing"),
  FlowWorks's wait on another mod, and an off with the same words but none of his stay `off_ready`. Alone, a wait on him
  reads `NOTHING FOUND`, exits 0, and a tick posts nothing.

- **readiness-git-times-are-read-once-per-reading.** A reading orders the readiness lists of every control-off mod
  with one `git status` and one `git log` (`pipe_off_end.prime_git_times`), not two per list file, and each mod's
  readiness answer is the same as when each list is asked alone.

## LIMITS

- The timer fires every 30 minutes. Danger: an asset idle beside eligible work, or work that waits on a Conductor act,
  for hours (2026-12-05: 4:10 PM to the owner's look). A finding waits at most two readings, one hour. A shorter period
  adds a reading of the ledger (about 4 s) and the control store to each firing, for a wait that the owner measured in
  hours.
- Two readings in a row before a delivery. Danger: a tick in flight (the Maturation tick lifts an off whose end
  condition reads true; the lane ticks every 10 minutes) shows a finding that the next tick ends by itself. Two
  readings 30 minutes apart span three lane ticks.
- `STALE_S` 3 hours for the lane and Maturation readings: the value of `conductor_stops.READING_STALE_S`. Danger: a
  stopped tick's old reading shown as now. A stale reading is `could not look`, never a finding.
- `TimeoutStartSec` of the service: a hang guard, never a speed bar (see the unit for its measured run).

## Offline simulation: yes, and why

Yes. The check is a pure function over its sources and its state file, and the tests run the real code on a fake clock
and fake sources: the 4:45 PM replay, the quiet cases, the streak over several readings, and the delivery into a
temporary run-end-wake folder with a fake live window. A copy of the logic is never made. The real readers are thin
calls of the functions named in "What it reads"; one live reading on Archmagi checks them.

## LIFE CYCLES

- **a firing:** `rm-idle-assets.timer` → `idle_assets_check.py tick` → read every source → findings → the streaks of
  `state.json` → the due findings posted through `run_end_wake.post` → the armed Conductor window wakes with them.
- **a look:** `idle_assets_check.py read` prints the findings now and exits with the four answers; it writes nothing.
- **a restart:** `seat_restart.py wake` → `_wake_idle` → one line from `state.json`.

## Planted faults (2026-12-05, each in a scratch copy; the unmutated copy read green)

Each fault went red in the test named in brackets: off_ready ignores readiness [replay]; owner-layer exclusion removed
[owner-holds]; account quiet removed [leave-line]; `DUE_READINGS` 1 [one-reading]; a blind source's streak dropped
[blind-source]; a stale reading trusted [blind-source]; a blind source read as nothing found [four-answers]; a quiet
tick posts [nothing-found]; the post drops its kind [delivery]; delivered never marked [one-reading]; the pause phrase
loosened to "pause lifts" [replay]; the wake line never STALE [restart-wake]; render mixes findings into the runs
[delivery]. 13 of 13 caught.

Later lists beside this page: `polish.md` (none yet).
