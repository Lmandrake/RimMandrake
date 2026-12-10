# BOUNDARY: a visit's wait names SteveDesktop's two games, and its model driver may hold them, Design Version 0.2.0

Code: `src/RimMandrake/rimflow/maturation_dispatch.py` (`steve_takes`, `steve_feed_off`, `host_games`,
`host_switch_refusal`, `drivers_text`, `run_game`, the remote-game lines of `game_hold`, `lock_says` and `placed_kw`, and
the game choice, `driver_busy` and `bridge_held` lines of `decide_ingame`), `src/RimMandrake/rimflow/maturation.py`
(`steve_mod_off`, `remote_idle`, `far_repair_text`, the remote-game lines of `bridge_idle`, `game_brief` and `launch_mod`,
and the "Where it runs" paragraph of `ingame_brief_text`), `src/RimMandrake/rimflow/game_names.py` (`elsewhere`,
`game_id`), `src/RimMandrake/Utils/game_instance.py` (`brief`'s `mach`), and the `host_games` setting of
`src/RimMandrake/rimflow/maturation_dispatch.json`.
Items: `RIMMANDRAKE_SEND_MOD_VISITS_TO_STEVEDESKTOP_TICK_SEES_TWO_OF_FOUR_GAMES`, written Mon 2026-11-23, and
`RIMMANDRAKE_LET_MODEL_DRIVERS_HOLD_STEVEDESKTOP_GAMES` (0.2.0; the owner, 2026-12-10: "Yes to lifting the driver rule for
SteveDesktop"). Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_tick_names_steve_games.py`
(which also runs on four planted faults, `--mutants`, and fails unless each goes red) or, for the section "A model
driver on a SteveDesktop game", in `src/RimMandrake/rimflow/selftest_drivers_hold_steve_games.py`. This page covers only these parts of the file; the rest has its own
pages.

## The failure this guards

- **Measured 2026-11-23, 6:29 AM PST.** `./pipe why ExplosiveKnockback` read "no game is free: ArchBig: ...; ArchSmall:
  ..." for in-game visit 4. It named two of the four games. The Conductor read it as "the tick does not see Steve1 and
  Steve2" and filed the item. The truth: SteveDesktop could take none of the 56 checks, because none carries a testq
  block (`testq_blocks.py derive ExplosiveKnockback`: 54 need the proof build or a modcheck chain, 2 need the full
  list). The line must say that, so a reader does not hunt a routing defect that is not there, and sees the one that is.

## ACCEPTS (the only inputs this is built for)

- **the-visit-facts.** The in-game facts `maturation.add_ingame` builds: `to_run` (the owed checks), `checks`, and
  `testq` (the checks with a testq block).

## DOES NOT SURVIVE (not promised)

- **the-lane-state.** The clause says what the visit feed would send, not whether Steve1 or Steve2 is busy now or the
  lane is paused. Two standing stops are read (next section): the host work switch and testq's fill.stop. The lane's state is `steve_games.json` and the `steve.idle_with_takeable_min` reading.
- **routing.** This clause sends nothing. `testq/visit_feed.py` sends a check with a testq block
  (`design/specs/2026-11-22-steve-idle-takeable/boundary.md`).

## PROMISES (each one is owed a test of the same name)

- **the-wait-names-steve-and-why-it-takes-none.** When a visit waits because no Arch game is free (`bridge_held`) or
  every Arch game is driven (`driver_busy`), and none of its owed checks carries a testq block, the line names
  SteveDesktop (Steve1, Steve2), says it takes none of the checks, and names the command that says why per check.
- **the-wait-names-what-the-feed-sends.** When some owed checks carry a testq block, the line says how many of the owed
  checks the visit feed sends to the lane and how many need a model driver on the games a driver may hold now.
- **the-wait-says-why-the-feed-sends-nothing.** When some owed checks carry a testq block, but the host work switch
  puts SteveDesktop on pipeline work only (`host_work_switch.py`) or testq's `fill.stop` stops the visit feed
  (`maturation.steve_mod_off`, the one reading), the line says SteveDesktop takes none of the checks now, names the
  switch or the stop, and says that all of them need a model driver on the games a driver may hold now. It never says that the
  feed sends them. Measured 2026-11-25 10:58 PM PST: the line said "the visit feed sends the lane 53 of 65 checks" of
  Explosive Knockback visit 2, while both stops stood; all 53 ran on ArchBig.
- **the-brief-says-why-the-feed-sends-nothing.** The Stage 6 driver's brief (`maturation.ingame_brief_text`) tells it
  to queue the testq checks with `testq.py submit` only when neither stop stands; under either one it names the cause
  and runs every check on Archmagi.
- **could-not-read-the-checks-is-unmeasured.** When the owed checks or their testq blocks could not be read, the clause
  reads UNMEASURED, never "takes none".

## A model driver on a SteveDesktop game (0.2.0)

- **Measured 2026-12-10.** Over three mods' visit rows, 295 of 528 SteveDesktop readings were COULD NOT LOOK (a
  scene that failed while it staged, picture checks, chain checks, a site refused for hostiles: work a script with no
  model cannot repair). A visit then waited for an Archmagi game (FlowWorks: `driver_busy`) while both SteveDesktop
  games were up.
- **The rule it lifts.** A full in-game driver held only ArchBig or ArchSmall: `decide_ingame` offered only
  `game_instances` (letters of this machine), `stage_host.stays` kept every game-driving run on Archmagi, and
  `launch_mod` refused an in-game visit on a host. No named danger stood behind it. The one real danger kept: the walk
  build is read on Archmagi (`build_match.py` `WALK_HOST`), so a row written on Steve1 or Steve2 counts at the walk only
  when its game build and mod hash match the walk's; a SteveDesktop game build that differs leaves its rows uncounted,
  as on any game.
- **Still not here.** A share run, a live holder and a Test Pilot sitting keep this machine's games
  (`game_instances`). The visit feed stays for checks that need no model.

### Promises

- **a-waiting-visit-drives-a-free-steve-game.** With ArchBig and ArchSmall held and Steve1 free, the tick launches the
  visit's driver on Steve1 (game id `stevedesktop`), started on SteveDesktop (`host`), and the shipped settings
  (`host_games`) name both SteveDesktop games.
- **steve2-when-steve1-is-driven.** With ArchBig, ArchSmall and Steve1 held, the driver goes to Steve2.
- **the-host-switch-keeps-drivers-off-steve.** While the host work switch puts SteveDesktop on pipeline work only, no
  visit driver goes there; the wait names Steve1, Steve2 and the switch.
- **the-launch-starts-the-driver-on-its-steve-game.** `launch_mod` given Steve2 starts the run on SteveDesktop
  (`detached_helper.py launch --host stevedesktop`) with `RM_GAME_INSTANCE=b`, reads Steve2's bridge, reads and repairs
  no deploy or companion on this machine, and its brief names Steve2 and the `maturation.py game-repair` its driver runs
  there before its first scene.
- **a-steve-lock-is-read-on-steve.** The bridge reading of Steve1 or Steve2 is its lock on SteveDesktop
  (`game_lock.py query <name> --json` in `~/rm/bench`, over the WSL door): FREE is takeable; HELD (the test lane's
  RUNNER included), his hold, a reading that fails and a flyer flight are not.
- **a-run-on-steve-is-named-by-its-steve-game.** A live driver whose run record names host SteveDesktop holds Steve1
  or Steve2, never this machine's game of the same letter.

### Limits

- `REMOTE_LOCK_TIMEOUT_S` (120 s, `maturation.py`). Danger: a hung ssh holds the Dispatch tick. Evidence: the query
  reads in about 50 ms on SteveDesktop and 0.8 s from Archmagi over the door (measured 2026-12-10). A reading not made
  in time is NOT TAKEABLE, and the visit waits one tick.

Later lists beside this page: `polish.md` (none yet).
