# Two Steve games at once on RimWorld 1.7

- **Name:** Two Steve games at once on RimWorld 1.7
- **Kind:** tool
- **Gets:** The SteveDesktop test lane gets back its second game (Steve2) on RimWorld 1.7, so two lane jobs run at once again, as the owner asked on 2026-11-23.
- **Added:** 2026-12-04
- **From ticket:** RIMMANDRAKE_OPEN_JAWABENCH_TEST_TOOLS_ON_ONE_SEVEN_SAVES
- **Code:** none, MEASURED 2026-12-04 by reading `src/RimMandrake/Utils/testq/testq.py`. `steve_games_share_a_log()` keeps Steve2 off while Steve2 expects 1.7 or later (commit 11f4031bf55e). No game writes a log of its own on 1.7.
- **Last offered:** never
- **His answer:** none yet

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

## Routes that are known (none built)

- **A log that the companion writes for each game.** The JawaBench companion would write every log line of its game
  into the game's own folder: `instances\b\Player.log` for Steve2, and its own file for Steve1. Each reader of
  `game_paths.PLAYER_LOG` and of the token would read that file. A named game already finds its token in a token file
  (`game_instance.read_token`). Game a would need the same.
  - Cost: the companion C#, plus every Player.log reader on the lane path (worker.py, modcheck, validation_core
    LogTap, live_site, rw_game.sh). Engine lines written before the companion loads (an early load death) would still
    be only in the shared log.
- **A second Windows user for Steve2.** Steve2 would get its own LocalLow, and so its own log. It needs a Windows
  account, a Steam login for it, and a start in session 1 under that user.
- **One game at a time (today).** This keeps all of the lane's evidence correct and gives up the second game's
  capacity.

## The owner's words that made Steve2 (from the boundary page of the two-game lane)

2026-11-23: *"Fill up Steve Desktop please... it can support two live games at a time."*
(`design/specs/2026-11-23-steve-two-games-lane/boundary.md`)
