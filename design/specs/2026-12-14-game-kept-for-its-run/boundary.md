# BOUNDARY: the game a launch chose is kept for that run until the run takes it, Design Version 0.1.0

Line: `RIMMANDRAKE_THE_GAME_THE_DISPATCH_STEP_CHOSE_FOR_A_RUN`, written 2026-12-14 on the Conductor's order ("the game
chosen at launch is kept for its run").

What happened: at 8:37 AM PST 2026-12-14 the Maturation tick's Dispatch step read Steve2 free and launched Pyrelands's
in-game visit 6. The tick filed the item, wrote the brief and started the run on SteveDesktop at 8:40:24; the host
made its clone in 42 s. Steve2's hold history (`DRIVER_LOCK.json.holds.jsonl`) shows the game free from 8:37:16 to
8:40:33, when a hand-launched worker with no mod took it. The visit's `bridge take` at 8:42 was refused (exit 75), and
the run ended with no check run. The deploy's keep (`driver_lock.reserve`, a mod keep) passes a take that names no mod,
and nothing at all was kept between a launch's choice and its run's take.

What happened to a walk: at 3:20 PM PST 2026-12-31 the Jawa walk stood ready on ArchSmall. The set-up released its hold,
and the walk's own take came after it. A launch had kept ArchSmall for its run, so that run took the game within 2 s, put
its own mods on it, and the user lost the staged walk. A walk of the user now has a keep of its own kind, and a hold
passes on in one write.

Code: `src/RimMandrake/rimflow/driver_lock.py` (`keep_for_walk`, `hand_over`, `_keep_fence`, `keep_for_run`, `run_keep`, `run_keep_dead`, `my_attempt`,
`unreserve`, and the run-keep part of `reservation`, `reserve`, `reserved_against`, `acquire` and `refusal`),
`src/RimMandrake/rimflow/game_lock.py` (`keep`, `unkeep`, the verb `keep`, the keep part of `query` and
`line`, and `hand_over` in `claim` and `run`), `src/RimMandrake/rimflow/host_guard.py` (`his_words` in `acquire`), `src/RimMandrake/rimflow/detached_helper.py` (`keep_chosen_game`, `game_kept_by_unit`, and their calls in
`launch` and `_launch_locked`), `src/RimMandrake/rimflow/maturation_dispatch.py` (`keep_game`, `unkeep_game`,
`real_launcher`, `keep_chosen_game`, their calls in `execute` and `walk_look_unit`, and the run-keep line of
`game_reservations`), `src/RimMandrake/rimflow/maturation.py` (the run-keep reading in `bridge_idle` and
`remote_idle`, and the take line of `BRIDGE_RULES`), `src/RimMandrake/rimflow/maturation_autonomy.py` (the `keep`
argument in `walk_look_launch`), and `src/RimMandrake/rimflow/cli.py` (`wait_for_kept_game`, `KEEP_POLL_S` and their
call in `cmd_bridge`). Tests: `src/RimMandrake/rimflow/selftest_game_kept_for_its_run.py` (each `t_` function is one
promise, by name). The rest of these files keeps its own page (`design/specs/2026-11-21-one-game-lock/boundary.md`,
`design/specs/2026-12-13-held-game-use/boundary.md`).

Offline simulation: yes. Every promise is a reading of one lock file and its `.reserved` record beside it, which a
temporary file stands in for; no game, bridge or unit is needed to decide it.

## The keep

- A run keep is the game's `.reserved` record with an `attempt`: the launch attempt id (`RM_ATTEMPT_ID`). The launched
  unit carries the same id in its environment, so its take is told from every other take.
- The writers: the Dispatch step, before it files the in-game visit's item (`execute`, over the game machine's door
  for another machine's game); `detached_helper.py launch` for every launch whose env names a game
  (`RM_GAME_INSTANCE`: the Dispatch step's, a holder run's, a continuation's, a hand launch's), first of its steps; and the
  walk-look unit's start. A later writer of the same attempt refreshes the record and never extends its end.
- The takers: every take goes through `driver_lock.acquire` (`rimflow bridge take`, `game_lock.py claim` and `run`,
  the walk look's `walk_stage.py`, the testq worker's `host_guard.held`), and the read-only gate `driver_lock.refusal`
  agrees with it.

## The walk keep and the hand-over

- A walk keep is a run keep with `walk: true`. Its attempt is the walk's id (HanSolo: `his-walk-<run folder>`). It names
  no unit and no launcher, so no death of a process ends it: `keep <Game> --attempt <id> --for <words> --unkeep` ends it, or
  `WALK_KEEP_S`. The record has the shape of a run keep, so an older copy of `game_lock.py` (a frozen snapshot) refuses too.
- The writers: HanSolo's walk tools, through `game_lock.py keep <Game> --attempt <id> --walk --for <words>`.
- A hand-over is `game_lock.py run <Game> --seat OWNER --hand-over ... -- CMD`, called inside the set-up's own hold: the
  lock record changes from the set-up to the walk in one write under the fence.

## ACCEPTS (the only inputs this is built for)

- **a-launch-that-names-its-game.** A launch whose env holds `RM_GAME_INSTANCE`, or a Dispatch row with `game` set.
- **a-lock-on-this-machine.** A game whose lock path resolves here (`game_lock.lock_path`); another machine's game is
  kept over its door (`game_lock.py keep` in that machine's seat clone).
- **a-run-that-carries-its-attempt.** A taker's `RM_ATTEMPT_ID` in its process environment.

## DOES NOT SURVIVE (not promised)

- **a-keep-whose-door-fails.** When the other machine cannot be reached, the tick writes no keep and says so on the
  row (`game_kept`); the host's launcher still keeps the game before its clone.
- **the-seconds-before-a-continuation-starts.** A stopped visit's continuation (the tick's carry step) is kept from its
  launch on the run's machine, after that machine's `./sync` (about 10 s), not from the tick's decision.
- **the-seconds-before-a-remote-walk-look-starts.** A walk look on another machine's game is kept from its start there
  (after `./sync`), not from the tick's choice.
- **a-launcher-killed-between-its-unit-and-the-unit-name.** Its keep reads its launcher dead and ends; the run then
  takes as before, unkept.
- **a-take-that-does-not-pass-driver-lock.** A tool that drives a game with no take is outside every lock.

## PROMISES (each one is owed a test of the same name)

- **a-kept-game-refuses-every-taker-but-its-run.** With a run keep standing, a take with no mod (the hand worker of
  2026-12-14) and a take of the same mod (a testq job) are refused with the run named; the take of the kept attempt
  passes, and it ends the keep.
- **his-owner-take-and-a-forced-take-pass.** His OWNER take and a `--force` take pass a run keep; a forced take by
  another run leaves the keep standing.
- **the-keep-ends-with-its-run-or-its-bound.** A keep whose unit systemd reads inactive, failed or not-found ends, and
  its record is removed; a unit that could not be read is never dead; a keep with no unit whose launcher process is
  gone ends; every keep ends at `RESERVE_S`.
- **a-keep-never-overwrites-another.** A keep for another attempt, or a deploy's keep for another mod, is never
  overwritten; the same attempt names its unit without a later end; a mod's unreserve never drops a run keep.
- **every-reading-agrees-with-the-take.** `game_lock.query` names the run a free game is kept for; the tick's
  bridge reading (`maturation.bridge_idle`, and `remote_idle` over the door) reads it NOT TAKEABLE for any other run and
  TAKEABLE for its own; `driver_lock.refusal` passes its own run.
- **the-run-waits-for-its-kept-game.** `rimflow bridge take` by the run a game is kept for, while another live
  process holds that game, waits and polls (`KEEP_POLL_S`) until the holder lets go; a run whose game is not kept for it,
  or whose keep ended, does not wait.
- **each-launch-that-names-a-game-keeps-it.** `detached_helper.keep_chosen_game` keeps the named game for the launch's
  attempt and puts that attempt in the env the unit carries, keeps the attempt a launcher chose before it, drops the
  keep of a launch that failed, and keeps nothing for a launch that names no game.
- **the-keep-comes-first-of-the-launch.** `detached_helper.launch` keeps the named game before any other step of the
  launch (the ledger read, the origin gate, the clone hold: 18 s on 2026-12-14, when a testq job took Steve2 at 9:50:41
  AM PST, 13 s after a continuation's launch began and 5 s before its keep), passes the attempt to those steps, and
  drops the keep when the launch is refused.

- **a-walk-of-the-user-refuses-every-run.** With a walk keep standing, a take by a run, a claim with the user's words
  (`--with-owner`), and a launch's or a deploy's new keep are refused with the walk named; `query` reads the free game as
  held for the user (exit 3). His OWNER take, a `--force` take and a take that carries the walk's id pass, and leave the
  keep standing. The walk keep
  takes the place of a launch's keep, never of another walk's.
- **his-words-pass-a-launchs-keep.** A claim with the user's words passes a launch's or a deploy's keep, as his OWNER
  take does.
- **a-keep-written-while-a-take-is-judged-refuses-it.** A take judges the keep again inside the fence: a keep written
  after the first look refuses it.
- **a-staged-walk-is-handed-over-with-no-gap.** A waiter that polls while the set-up's hold passes to the walk's gets
  nothing: each read of the lock names the set-up or the walk, the generation grows by one, and the end of the set-up's
  own process leaves the walk's hold standing.
- **a-hand-over-takes-only-the-callers-own-hold.** `--hand-over` replaces a hold of the caller's own process tree only;
  another live driver still refuses it, and on a free game it is an ordinary take.

## LIMITS

- `WALK_KEEP_S` 12 h (`driver_lock.py`): the longest a walk keep stands. Danger: a walk that nobody ended keeps its game
  from every run for good. Evidence: the holder of a HanSolo walk ends itself at 12 h (`walk.py`
  `HOLD_MAX_S`), and `walk.py end` drops the keep at once. It ends no work.

- `RESERVE_S` 1800 s (`driver_lock.py`): the longest a run keep stands. Danger: a run that never takes its game keeps
  it from every other run. Evidence: the constant's own lines (tick gaps up to 1,245 s), and this page's incident: the
  choice to the take took 4 min 15 s (8:37:45 to 8:42). It ends no work: the game is free again.
- `cli.KEEP_POLL_S` 15 s: the wait's poll. Danger: a wait for good; the wait ends when the keep ends. It ends no work.
- `driver_lock._unit_state` timeout 30 s: one `systemctl show`. Danger: a hung systemd holds a take; a timeout reads
  "unknown", which is never dead.

Later lists beside this page: `polish.md` (none yet).
