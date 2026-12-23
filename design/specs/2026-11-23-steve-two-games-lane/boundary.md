# BOUNDARY: the SteveDesktop lane drives Steve1 to Steve4 at once, Design Version 0.3.0

Code: `src/RimMandrake/Utils/testq/testq.py` (`STEVE2`, `STEVE3`, `_extra_game`, `EXTRA_GAMES`, `game_on`, `extra_on`, `game_runner`, `on_steve`, `steve2_on`, `steve_lanes`, `games_reading`, `remote` with `host`, `worker_for`, `admit` with `host`, `lane_running`, the tick's Steve2 step, `fill_plan`'s busy rule), `infrastructure/stevedesktop/worker.py` (`STEVE_LANE`, `staged_companion`, `Attempt.load`'s fresh PID checks, `Attempt.mods_dir`, `Attempt.companion_dir`, the kept environment of `spawn`, `proof_verdict`, `real_list_cmd` and its two calls in `compose_then_load` and the tier swap), `src/RimMandrake/Utils/testq/visit_feed.py` (the in-flight rule of `step`), `src/RimMandrake/Utils/testq/fault_monitor.py` (`gate`, `worker_busy`, the not-quarantined count), `src/RimMandrake/Utils/testq/ingest.py` (`env_window`, `ingest_group`'s config), `infrastructure/stevedesktop/sync_test_mods.py` (`site_saves`' extra targets, `--also-saves`, `def_settings`, `--def-settings`), `testq.py`'s `site_stage_argv` and `def_settings_digest`.
Item: `RIMMANDRAKE_FILL_BOTH_STEVEDESKTOP_GAMES_HE_SAYS_IT_HOLDS_TWO`, written 2026-11-23. The owner's words that night:
*"Fill up Steve Desktop please... it can support two live games at a time."* Each promise has a test of its name in
`src/RimMandrake/Utils/testq/selftest_testq_steve2.py`. This page covers only these parts of the files named; the rest
of each file has its own page or none.

Game names: Steve1 is lock key `stevedesktop` (testq host `stevedesktop`), Steve2 is lock key `stevedesktop.b` (testq
host `stevedesktop.b`), Steve3 is lock key `stevedesktop.c` (testq host `stevedesktop.c`), Steve4 is lock key
`stevedesktop.d` (testq host `stevedesktop.d`); the map is
`src/RimMandrake/rimflow/game_names.py`.

Version 0.2.0 (item `RIMMANDRAKE_ADD_STEVE3_AND_MEASURE_HELD_GAME_USE`, 2026-12-13; the owner that day: "if we can have
three games on this machine now, that's perfectly acceptable. Even 4 would be, so long as we're efficiently using the
time") adds Steve3. Every game after Steve1 is a row of `testq.EXTRA_GAMES` (its name, letter, runner clone, worker
home and env prefix); each Steve2 promise below holds for Steve3 with its own names (`steve3.on`, `steve3.stop`,
`~/rmbig/runner_c`, `/mnt/d/RimTest/testq.c`, `game_instance.py env c`, `stevedesktop.c_paused.json`). The Steve3
promises have tests of their names in `src/RimMandrake/Utils/testq/selftest_testq_steve2.py` (the `t_steve3_*` and `t_three_*` tests).

Version 0.3.0 (line `RIMMANDRAKE_SET_UP_STEVE4_A_FOURTH_GAME_ON_GUARDIAN_OPEN`, 2026-12-22; the owner that day: "yes", to
a fourth game on Guardian) adds Steve4, and makes `game_names.GAMES` the one list: `testq.EXTRA_GAMES` is built from it, so
a game there has its switch (`steve<n>.on`, `.stop`), runner clone (`game_names.lane_clone`), worker home
(`/mnt/d/RimTest/testq.<letter>`) and env names with no row typed here. Each Steve3 promise below holds for Steve4 with
its own names. The tests of the version are in `src/RimMandrake/rimflow/selftest_one_game_list.py`.

## ACCEPTS (the only inputs this is built for)

- **steve2-on-switch.** `QHOME/steve2.on` exists: the dispatcher drives Steve2. `QHOME/steve2.stop` beside it stops
  Steve2 again. Neither file: Steve2 takes nothing, and the lane is one game as before.
- **steve2-on-the-machine.** On SteveDesktop, Steve2 has its own install (`game_instance.py install b`), its own runner
  clone (`TESTQ_REMOTE_RUNNER_B`, default `~/rm/runner_b`) and its own worker home (`TESTQ_STEVE2_HOME`, default
  `/mnt/d/RimTest/testq.b`). The worker for Steve2 runs with `game_instance.py env b` in its environment.
- **a-job-of-lane-stevedesktop-or-any.** A pending job whose lane is `stevedesktop` or `any`. Lane `stevedesktop`
  names the machine: either game may take it.

- **steve3-on-the-machine.** On SteveDesktop, Steve3 has its own install (`game_instance.py prepare c`, which copies
  game a's install into `D:\ClaudeWork\rimmandrake\instances\c\game`), its own runner clone (`TESTQ_REMOTE_RUNNER_C`,
  default `~/rmbig/runner_c` on the second NVMe disk, borrowing `~/rm/store.git`; `~/rm` had no room for a third runner clone on 2026-12-13) and its own worker home (`TESTQ_STEVE3_HOME`, default
  `/mnt/d/RimTest/testq.c`). Its bridge port is 5176 (`game_instance.port`).

- **a-later-game-on-the-machine.** Steve4 and each later game: an install that `game_instance.py prepare <letter>` made, and
  the runner clone `~/rmbig/runner_<letter>`. The bridge port is 5174 plus the letter's place (Steve4: 5177).

## DOES NOT SURVIVE (not promised)

- **a-full-list-on-both-games.** Every SteveDesktop list is a tier of at most the 100 mods on that machine; two such
  games fit in its memory (127.9 GB, 106.5 GB free with Steve1 up at 4.5 GB private, measured 2026-11-23 02:20 PST).
  A list near Archmagi's full 316 mods on both games is not measured.
- **a-third-party-mod-updated-after-steve2s-copy.** Steve2's `Mods` copy of a third-party mod is the copy of the day
  `install b` ran (`install b --refresh` adds and updates). `sync_test_mods.py` writes Steve2's Mods only when `--also-mods` names them.
- **a-stale-steve2-runner-clone-code.** Steve2's worker pulls `runner_b` before each attempt, as Steve1's does; a
  runner_b that cannot pull refuses the job (REFUSED/SYNC), which pauses Steve2 only.

- **a-full-list-on-three-games.** Three tier lists measured on SteveDesktop 2026-12-13 (see the item's result); a
  full list on any Steve game is not measured.

## PROMISES (each one is owed a test of the same name)

- **every-reader-takes-the-games-from-the-one-list.** The game lock, the bridge port, the lane's rows, the run's home
  games, the alarms' reader, the host switch, the visit rows, the filing gate, the control snapshot, the router's
  simulation, the host probe, the family-clean unit, the test centre's env and the worker's own-clone check each hold every
  Guardian game of `game_names.GAMES`; one that misses a game fails by the reader's name.

- **steve3-is-a-named-game.** `game_names` maps Steve3 to `stevedesktop.c`, `game_lock.REMOTE_GAMES` names it, and the
  lane's `STEVE_HOSTS` and `GAME_NAMES` hold it, so every reader that loops over the games reads it.
- **steve3-off-by-default.** With `steve2.on` and no `steve3.on`, a tick admits one job each to Steve1 and Steve2 and
  none to Steve3, and Steve3's worker runs no attempt.
- **three-jobs-run-at-once-one-per-game.** With `steve2.on` and `steve3.on` and three ready jobs, one tick admits one
  job per game; three attempts are alive at once; `steve_games.json` names Steve3 beside the others; each result lands
  in `done/` with its own host.
- **steve3-stop-file-wins.** `steve3.stop` beside `steve3.on` stops admissions to Steve3.
- **steve3-command-carries-its-game.** The remote command and the idle stop for Steve3 run in `runner_c`, evaluate
  `game_instance.py env c` and fail closed (`&&`), and export Steve3's own TESTQ_HOME, the host `stevedesktop.c` and
  Steve1's companion inbox.
- **site-saves-reach-steve3.** The tick's site copy names Steve3's Saves (`instances/c/Saves`) while `steve3.on`.

- **steve2-off-by-default.** With no `steve2.on`, a tick sends no command to Steve2's worker, and two waiting jobs
  run one after the other on Steve1.
- **two-jobs-run-at-once-one-per-game.** With `steve2.on` and two ready jobs, one tick admits one job to Steve1 and
  one to Steve2; both attempts are alive at the same time, and each result lands in `done/` with its own host
  (`stevedesktop.b` for Steve2's).
- **steve2-respects-the-machine-pause-and-its-own.** Steve2 admits nothing while `paused.json` (the machine's pause:
  a fault window, a reboot, a hand pause) stands, or while its own `stevedesktop.b_paused.json` stands. Steve2's own
  pause does not stop Steve1. `testq.py resume --lane stevedesktop.b` lifts Steve2's own pause.
- **steve2-driven-on-one-seven.** `steve2.on` drives Steve2 on RimWorld 1.7 as on 1.6: two jobs run at once, one per
  game. On 1.7 both games write the Windows user's one `Logs` folder, and a second game's start truncates the first
  game's live log (measured 2026-12-04, `design/specs/2026-12-03-rimworld-1-7-move/probes/jbt17/README.md`).
  `log_route.py` gives each game its own Player.log (`design/specs/2026-12-04-one-log-per-game/boundary.md`).
- **steve2-stop-file-wins.** `steve2.stop` beside `steve2.on` stops new admissions to Steve2; a running Steve2 job
  is still reconciled to `done/`.
- **steve2-command-carries-its-game.** The remote command for Steve2 runs in `runner_b`, evaluates
  `game_instance.py env b` and fails closed (`&&`) when that fails, and exports Steve2's own TESTQ_HOME, the host
  `stevedesktop.b` and Steve1's companion inbox.
- **filler-fills-an-idle-game.** `fill_plan` reads the lane busy only while a ready job is pending or each eligible
  Steve game has a running job on its own host. The filler can pick while Steve1 is running and Steve2 is idle,
  or while Steve1 is idle and Steve2 drains under `steve2.stop`. A chain running on the draining game stays
  excluded from the pick. With only that chain available, the filler returns `exhausted`.
- **visit-feed-one-mod-per-game.** The visit feed queues a second visit job while one runs, for a different mod,
  when two Steve games are live; never a second job for a mod already in flight, never one while a visit job is
  pending.
- **steve2-results-are-steve-results.** A done record from Steve2 is inside SteveDesktop's fault windows: the fault
  gate quarantines it like Steve1's, ingest's environment check reads the windows for it, and ingest verifies it
  under config `steve-<profile>`.
- **fault-drain-waits-for-both-workers.** `fault_monitor.worker_busy` is True while either worker is busy, so a
  drain-and-reboot never takes Steve2's game mid-job.
- **steve2-worker-is-a-steve-lane.** A worker with `TESTQ_WORKER_HOST=stevedesktop.b` takes the SteveDesktop paths
  (the list reset repair, the kept-game probe, the dump), not the Archmagi ones; it reads its staged companion from
  `TESTQ_COMPANION_INBOX` when that is set; and its detached attempt keeps the `GABP_` port and token of its game.
  When it recycles a responsive Steve2 past the eight-hour limit, it reads the fresh PID from the named launch
  line and continues through attestation and the run.
- **steve2-reads-its-own-install.** The Mods folder that Steve2's worker attests, and the companion that it checks and
  installs, are those of Steve2's own install (`<data folder>/game`), never Steve1's. With no data folder named, the
  folder does not exist and the job ends before its load.
- **a-test-worker-never-writes-this-machines-real-list.** A worker run by a test (`TESTQ_SKIP_PULL=1`) that names no
  `TESTQ_CMD_COMPOSE` runs no compose, and says `compose: skipped`; one that names no `TESTQ_CMD_TIERSWAP` runs no
  tier swap and ends INVALID/LOAD by that name. A command the test names still runs, and the lane's own worker still
  composes and swaps for real. (2026-11-27 06:52 PST: this page's recycled-worker test, with `RM_GAME_INSTANCE=b` and
  no compose command, ran the real `modcheck compose Mock` and put ArchSmall's live list on MINIMAL under a live run:
  RIMMANDRAKE_TRACE_ARCHSMALL_TIER_SWAP_UNDONE_BEFORE_LAUNCH.)
- **site-saves-reach-steve2.** `sync_test_mods.site_saves` pushes each registered site save into every target Saves
  folder it is given (`--also-saves`), and the tick's copy names Steve2's Saves
  (`/mnt/d/ClaudeWork/rimmandrake/instances/b/Saves`) while Steve2 is switched on. (A Pyrelands job on a game with no
  site save polls 420 s and reads UNMEASURED SITE: RIMMANDRAKE_ROUTE_PYRE_TESTQ_OFF_STEVE_NO_SITE_THERE.)
- **steve-games-load-archbigs-def-set.** The tick's copy (`sync_test_mods.py --sites`) also puts each file of
  `game_instance.DEF_SHAPING_SETTINGS` (Cherry Picker's removal list) from ArchBig's Config into the Config beside
  each target Saves folder, Steve1's and Steve2's, compared by sha256; a new file on ArchBig moves the tick's key, so
  the copy runs once more; a tick that copies nothing touches `QHOME/site_saves_stage.json`, so its mtime is the last
  tick that weighed the copy. `--def-settings` alone exits 0 when every game holds ArchBig's file, 1 when one differs,
  2 when it could not look. (2026-11-28: Steve1 and Steve2 held no `Mod_3521312241_Mod_CherryPicker.xml`, so they
  removed none of the campaign's defs; ArchSmall's save of the same gap loaded on ArchBig with 132 errors:
  RIMMANDRAKE_CHECK_STEVEDESKTOP_CHERRY_PICKER_SETTINGS_ARCHSMALL_HAD_NONE.)
- **a-tick-with-both-games-busy-writes-the-reading.** Each tick that reached SteveDesktop writes `QHOME/steve_games.json`
  (each game: off, paused, idle or the job it runs; `both_busy`). Only a tick in which every switched-on game runs a
  job, and at least two do, writes `QHOME/steve_both_busy.json` (the busy games' jobs), so its age is the time since
  the switched-on games were last busy together.
- **the-promise-reading-goes-stale-only-for-a-free-game-beside-work.** Each tick that reached SteveDesktop with no
  free Steve game beside a ready pending job writes `QHOME/steve_no_free_game_beside_work.json`. A free game is one
  that `steve_lanes` lists and that is idle (not running a job, not under the machine's pause or its own, and not held
  outside testq by a live `host_guard` driver or `./pipe off game:<g>` in `worker_hold`). A ready job
  is one that `ready` admits (not owner-gated, due, lane `stevedesktop` or `any`). So the file's age is the time a
  free game has sat idle while a job waits, or the time since a tick reached the machine: the item's `--live` promise
  reads it. A dry queue, `fill.stop` and a pause do not age it. `steve_games.json` names the free games beside work
  (`free_beside_work`) and the count of ready jobs that wait (`waiting`). Its test runs `selftest_steve_lane_promise.py`
  (the item's class guard; in process, fast). (2026-11-25 and 2026-11-28: the both-busy reading reopened the item for a
  lane that did its job: the Conductor's `fill.stop`, then the owner's lane pause; then the filler, which queues only
  owed work since `d08d5a44a3`, found none under the owner's throttle to one mod.)
- **a-proof-that-crashes-is-unmeasured-not-fail.** A live-proof line that exits 1 with its output ending in an uncaught
  Python exception (a traceback, then an unindented `SomethingError: ...` line, with no PASS or FAIL word after it; an
  exit hook's line such as `[bridge split] ...` may follow) reads UNMEASURED ("crashed: could not look"), never FAIL;
  a FAIL line printed after a quoted traceback stays FAIL. (2026-11-23: the Rot giants' proof died on
  `ModuleNotFoundError: numpy` under SteveDesktop's Windows python and was recorded FAIL, J20261123T115429Z-9dd04f.)
