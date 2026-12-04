# BOUNDARY: one Player.log per game when two RimWorld 1.7 games run as one Windows user, Design Version 0.1.0

Code: `src/RimMandrake/Utils/log_route.py` (all of it); in `src/RimMandrake/Utils/game_instance.py` the start window
in `fire_a` and `_launch_named`, `a_player_log` and `_named_logs`; in `src/RimMandrake/Utils/game_paths.py`
`player_log_in` and the `Logs.a` rule of `_log_folder`; `rimbridge_client.newer_player_log`;
`infrastructure/stevedesktop/worker.py` `game_log_path`; `infrastructure/stevedesktop/rw_game.sh` `newest_log` and the
start of game a in `up`. Item: `RIMMANDRAKE_RESTORE_SECOND_STEVE_GAME_ON_ONE_SEVEN_LOGS_COLLIDE`, written 2026-12-04.
Each promise has a test of its name in `src/RimMandrake/Utils/selftest_log_route.py`. This page covers only these parts
of the files named. The rest of each file has its own page or none.

## Why

RimWorld 1.7 writes `Player.log` in `<LocalLow>\Ludeon Studios\RimWorld by Ludeon Studios\Logs`, and nothing moves it
(decompiled 1.7.5028 `Bootstrap.ResolveLogDataRoot`, which takes `SHGetKnownFolderPath(LocalLow)`, and `-logfile` and
`-savedatafolder` do not move it). The start of a second game of the same Windows user truncates the live log of the
first game (`Waylith.Logging.FileLog.StartLocked`: `FileMode.Create`). Measured on SteveDesktop 2026-12-04:
`design/specs/2026-12-03-rimworld-1-7-move/probes/jbt17/README.md`.

The route: `Logs` becomes a directory junction. During the start of a game, the junction points at that game's own
folder. Waylith opens `Logs\Player.log` once, early in the boot (`WaylithRuntime.ConfigurePaths` ->
`FileLog.SetDirectory`). After that open, the junction points back at game a's folder. A game keeps writing to the file
that it opened, wherever the junction points later.

Measured on Archmagi 2026-12-04 (scratch folders, .NET FileStreams with Waylith's open mode, no game):
- a file opened through junction `Logs -> A` keeps taking writes into `A` after `Logs` is removed and made again as
  `Logs -> B`, and a `FileMode.Create` open through `Logs -> B` lands in `B` (A read `a1,a2`, B read `b1,b2`);
- a real folder that holds an open file cannot be renamed ("Access to the path is denied");
- an override of `USERPROFILE` or `LOCALAPPDATA` in the process does not move `SHGetKnownFolderPath(LocalLow)`, so a
  route through the environment does not exist;
- WSL reads the junction as a symlink (`readlink` gives the `/mnt/...` target), and `rm` of it removes the junction
  only.

Why this and not the companion writing its own log (the route the Conductor first named): the junction gives each game
every line of its own log, engine lines before any mod loads included, with no C#, and game a's bridge token stays in
game a's own log, so no token file is needed. The readers change only where they pick the folder.

## Terms

- **The shared folder**: game a's LocalLow folder (`game_instance.a_config_dir()`'s parent).
- **`Logs`**: `<shared folder>\Logs`, the folder that 1.7 writes, a junction once routed.
- **A game's own folder**: game a: `<shared folder>\Logs.a`; a named game (b): `<instances root>\<letter>\Logs`.
- **A start window**: from before a game's start until its own `Player.log` is opened (or the start is seen to fail),
  under one lock per machine (`<shared folder>\Logs.route.lock`, a directory).

## ACCEPTS (the only inputs this is built for)

- A start of a game through `game_instance.launch`, `game_instance.fire_a` (and so `launch_ready.py`), or
  `rw_game.sh up` (game a through `log_route.py window a -- <start>`; a named game through `game_instance.launch`).
- A machine where a named game expects RimWorld 1.7 or later (`game_version.expected_for(<its name>)`), or whose `Logs`
  is already a junction. On any other machine, game a's start leaves `Logs` as it is (ArchBig while ArchSmall is 1.6).
- A named game that expects 1.6 is not routed: its `-logfile` keeps its log apart, as before.

## DOES NOT SURVIVE (not promised)

- **a-start-outside-the-tools.** A game started by hand or by Steam itself (not through the tools above) during another
  game's start window opens its log in the other game's folder and truncates it. A window lasts from the start until
  the log opens (seconds after the process appears). Outside a window the junction points at game a's folder, so a
  hand start of game a is safe.
- **a-death-before-the-log-opens.** A game that dies before Waylith opens its log writes no log at all. The window ends
  when the process is gone, and the reader of that game finds no fresh log in its own folder. No other game's log holds
  its lines either: each game's lines are only ever in its own folder, so the folder (not the content) says which game
  died. Lines from before the open are held in Waylith's backlog and written into the game's own file at the open.
- **crash-reports-in-the-shared-folder.** Waylith's crash reports go to the log data root (the shared folder itself),
  not `Logs`, so both games' crash reports land in one folder. No reader on the lane path reads them.
- **a-hand-removed-junction-while-a-game-runs.** If `Logs` is made a real folder again while a game holds a file in it,
  a named game's start is refused (next promise) until game a stops. The next start of game a then routes again.

## PROMISES

- **route-points-the-link-at-the-starting-game.** In a start window, `Logs` is a junction to the starting game's own
  folder (made when absent). When the window ends, `Logs` points at `Logs.a`, whatever happened in the window.
- **route-converts-a-real-logs-folder-once.** A real `Logs` folder becomes `Logs.a` with its files, and `Logs` becomes
  the junction, when no game holds a file in it. When `Logs.a` already exists, the files of `Logs` move into it.
- **named-start-refuses-while-the-shared-folder-is-held.** A named game's start, while `Logs` is a real folder that
  cannot be renamed (a running game holds its log there), is refused with the repair named (stop game a once; its next
  start routes). Game a's start in the same state goes on unrouted, as before this page, and says so.
- **no-route-where-no-named-game-runs-1-7.** Game a's start on a machine whose named games all expect a RimWorld before
  1.7, with `Logs` a real folder, takes no lock and changes nothing.
- **one-window-at-a-time.** Two starts on one machine never hold a window at once: the second waits for the first. A
  lock older than `LOCK_STALE_S` is broken, and the break is said in the start's text.
- **window-ends-when-the-log-opens-or-the-game-is-gone.** The window ends when the starting game's own `Player.log` is
  written at or after the start, when the game's process appeared and is gone, when no process appeared within
  `SEEN_S`, or at `OPEN_BOUND_S`. The text names which.
- **two-games-two-logs.** Two fake 1.7 games that open `Logs\Player.log` as Waylith does (delete `Player-prev.log`, move
  `Player.log`, open with truncation), started one after the other through the windows: each game's log holds all of
  its own lines, before and after the other's start, and none of the other game's.
- **readers-read-each-games-own-log.** For game a, `game_paths` (`PLAYER_LOG`, `player_log_in`),
  `rimbridge_client.newer_player_log`, `game_instance.a_player_log`, `worker.game_log_path` and `rw_game.sh`'s
  `newest_log` read `Logs.a` when it exists, never the junction. For a named game they read its own folder.
  `game_instance._named_logs` lists no log of another game.

## LIMITS

- `SEEN_S` = 180 s: a start whose process never appears. Danger: a window held for a game that never came holds every
  start of the other game on the machine. Evidence: Steam's own launch of game a showed its process in 29 s with a cloud
  sync (2026-11-16); `game_instance.STEAM_SEEN_S` waits 120 s for it.
- `OPEN_BOUND_S` = 900 s: a process that lives but never opens its log (a hang before `ConfigurePaths`). Danger as
  above. Evidence: Waylith opens its log in the boot, before any mod loads; the time from process start to the open is
  UNMEASURED, so the bound is long, and the two ends above end a window sooner in every case measured.
- `LOCK_STALE_S` = `SEEN_S` + `OPEN_BOUND_S` + 60 s: a lock left by a killed start. No window lives longer.

## Offline simulation: yes

`selftest_log_route.py` runs the real `log_route` code on POSIX temp folders, with a symlink for the junction. Fake games
open their logs as Waylith does. The Windows calls (`mklink /J`, the rename of a held folder) are the only parts it
does not run. The live proof on SteveDesktop covers them (the item's notes give the reading).
