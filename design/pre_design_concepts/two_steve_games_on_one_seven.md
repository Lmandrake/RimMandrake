# Two Steve games at once on RimWorld 1.7

- **Name:** Two Steve games at once on RimWorld 1.7
- **Kind:** tool
- **Gets:** The SteveDesktop test lane gets back its second game (Steve2) on RimWorld 1.7, so two lane jobs run at once again, as the owner asked on 2026-11-23.
- **Added:** 2026-12-04
- **From ticket:** RIMMANDRAKE_OPEN_JAWABENCH_TEST_TOOLS_ON_ONE_SEVEN_SAVES
- **Code:** `src/RimMandrake/Utils/log_route.py`. `Logs` is a directory junction that points at the starting game's own folder during each start. Commit 11f4031bf55e kept Steve2 off on 1.7 (`steve_games_share_a_log()`); that gate is removed.
- **Last offered:** never
- **His answer:** none yet
- **Went to:** item RIMMANDRAKE_RESTORE_SECOND_STEVE_GAME_ON_ONE_SEVEN_LOGS_COLLIDE, on the Conductor's order of
  2026-12-04. Built as a junction route, not a companion log: `src/RimMandrake/Utils/log_route.py`, page
  `design/specs/2026-12-04-one-log-per-game/boundary.md`.

## Why Steve2 is off on 1.7

Measured on SteveDesktop on 2026-12-04 (`design/specs/2026-12-03-rimworld-1-7-move/probes/jbt17/README.md`):

- RimWorld 1.7.5028 writes `Player.log` to `<LocalLow>\Ludeon Studios\RimWorld by Ludeon Studios\Logs`, and nothing
  moves it.
  - Decompiled `RimWorld.dll` `RimWorldWaylith.Bootstrap.ResolveLogDataRoot()` returns `SHGetKnownFolderPath(LocalLow)`.
    No command-line argument changes it.
  - Measured: `-logfile` and `-savedatafolder` do not move the log. `-savedatafolder` still moves the saves and the
    Config.
- Both Steve games run as the one Windows user `sjlewis`, so both write one file.
- The second game's start truncates the first game's live log. Decompiled `Waylith.dll`
  `Waylith.Logging.FileLog.StartLocked` deletes `Player-prev.log`. It then tries to move `Player.log`, which fails
  silently while the other game holds the file. Then it opens `Player.log` with `FileMode.Create`, which truncates it.
- After that, both games write at their own offsets into the same file.
- Steve1 (game a) finds its bridge token only in that log, so Steve1 can no longer be driven once Steve2 starts.

## Routes that are known (the junction route is built)

- **A log that the companion writes for each game.** The JawaBench companion would write every log line of its game
  into the game's own folder: `instances\b\Player.log` for Steve2, and its own file for Steve1. Each reader of
  `game_paths.PLAYER_LOG` and of the token would read that file. A named game already finds its token in a token file
  (`game_instance.read_token`). Game a would need the same.
  - Cost: the companion C#, plus every Player.log reader on the lane path (worker.py, modcheck, validation_core
    LogTap, live_site, rw_game.sh). Engine lines written before the companion loads (an early load death) would still
    be only in the shared log.
- **A second Windows user for Steve2.** Steve2 would get its own LocalLow, and so its own log. It needs a Windows
  account, a Steam login for it, and a start in session 1 under that user.
- **A junction for `Logs` (built).** Waylith opens `Logs\Player.log` once in the boot. During each start, `Logs`
  points at the starting game's own folder, and then back at game a's folder (`Logs.a`). Each game keeps writing to the
  file that it opened. Measured on Archmagi 2026-12-04 with scratch folders (the boundary page names the readings). It
  needs no C# and no token file, and engine lines from before any mod loads land in the game's own log.
- **One game at a time (before the junction).** This keeps all of the lane's evidence correct and gives up the second game's
  capacity.

## The owner's words that made Steve2 (from the boundary page of the two-game lane)

2026-11-23: *"Fill up Steve Desktop please... it can support two live games at a time."*
(`design/specs/2026-11-23-steve-two-games-lane/boundary.md`)
