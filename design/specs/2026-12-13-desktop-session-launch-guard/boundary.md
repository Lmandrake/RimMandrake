# BOUNDARY: Desktop session and non-elevated launch guard, Design Version 0.2.0

Code: `src/RimMandrake/Utils/game_instance.py` (`SESSION_OK`, `_session_script`, `windows_session`, `session_refusal`, `session_guard`, `launch`, `main` `session-check`, `_list_script`, `games`, `_log_heads`, `_log_owner`, `procs`), `infrastructure/stevedesktop/rw_game.sh` (`up` desktop-session check).
Item: `HARNESS_REPAIR_CAUSE_FB21CC5D`, written 2026-12-13; promise another-instances-closing-game-keeps-its-owner: `HARNESS_REPAIR_CAUSE_8B4ECB27`, 2026-12-14; promise fresh-process-reads-a-closing-games-owner-in-its-log: `HARNESS_REPAIR_CAUSE_0B3F6FA7`, 2026-12-26. Each promise has a test of its name in `src/RimMandrake/Utils/selftest_desktop_session_launch_guard.py`, except another-instances-closing-game-keeps-its-owner and fresh-process-reads-a-closing-games-owner-in-its-log, tested in `src/RimMandrake/Utils/selftest_game_instance_other_closing.py`. This page covers only these parts of the files named; the rest of each file has its own pages or none.

The fault: on 2026-12-13, a remote caller reached SteveDesktop through Windows OpenSSH (`ssh stevedesktop wsl.exe bash -s`, which runs in Windows Session 0 with an Administrator token) instead of Tailscale WSL SSH (`ssh mandrake@stevedesktop-wsl`, non-elevated Session 1), and ran `game_instance.py launch b --wait`. Neither `game_instance.py launch` nor `rw_game.sh up` checked the Windows session or elevation before starting RimWorld. RimWorld.exe started four times in Session 0 as Administrator (pids 39980, 37352, 39656, 42208). Each Session-0/elevated game failed `SteamAPI.Init()` and hid `Win32_Process.CommandLine` from non-elevated Session-1 callers. Non-elevated `testq` workers on `stevedesktop.b` then called `game_instance.py pid`, hit `BLIND: cannot read the command line of game pid [37352], so it cannot be told apart`, and ended `REFUSED/LOAD` (`J20261213T171908Z-ef8141.a1`, `J20261213T173025Z-8706cf.a1`).

## Offline simulation

Offline simulation: no, and why — `windows_session`, `session_refusal`, `session_guard`, `rw_game.sh up`, and `procs` are checks over one PowerShell query and one process-list query; `games` also keeps, for its own process's life, the owner of each game process (pid and creation time) whose owner it read (`_SEEN`), and reads the head of the machine's game logs for a game with an empty command line. Unit tests on `fake_two_games.py` with fake PowerShell responses cover every branch deterministically. Live verification on SteveDesktop checks both `ssh stevedesktop wsl.exe` (refused, exit 3) and `ssh mandrake@stevedesktop-wsl` (allowed, exit 0), plus a real `testq` re-run on `LeaningScrub`.

## ACCEPTS (the only inputs this is built for)

- **windows-session-query.** PowerShell returning `SESSION|<int>|<True|False>` followed by `SESSION-OK` on stdout with exit code 0.
- **process-list-rows.** `Win32_Process` rows formatted `pid|start|s<session>|cmd` (or legacy `pid|start|cmd` with `session=None`) followed by `GAME-LIST-OK`.
- **game-log-header.** The first block of a RimWorld 1.7 log (`<root>/<letter>/Logs` and game a's log folder; `Player.log`, `Player-prev.log`): `Started:` with its UTC offset, `Process: pid <n>` and `Command:` with the game's full command line.

## DOES NOT SURVIVE (not promised)

- **already-running-elevated-game.** Another tool outside `game_instance.py` and `rw_game.sh` can still start an elevated Session-0 RimWorld directly. Non-elevated Session-1 callers still refuse (`BLIND`) rather than guessing, and `procs()` names Windows session 0 in the `BLIND` diagnostic.
- **closing-game-with-no-log-header.** A game whose command line is already empty when this process first lists it, and that no log header names (RimWorld 1.6, or a game that closes before it writes its log), has no owner: `procs()` still raises `Blind`.
- **no-powershell.** If PowerShell cannot run or times out, `windows_session()` raises `Blind` (exit 2) rather than allowing a launch on a guess.

## PROMISES (each one is owed a test of the same name)

- **launch-refuses-session-zero.** `game_instance.py launch` (for both game `a` and named game `b`) exits `3` (`EX_REFUSED`) before Steam, `prepare`, or RimWorld starts when PowerShell reports `SessionId == 0` (elevated or non-elevated), and stderr names Windows session 0 and `ssh mandrake@stevedesktop-wsl`.
- **launch-refuses-elevated-desktop-session.** `game_instance.py launch` exits `3` (`EX_REFUSED`) before RimWorld starts when PowerShell reports `SessionId == 1` with `Administrator == True`, and stderr names elevated/Administrator privileges.
- **launch-blind-when-session-unreadable.** `game_instance.py launch` and `game_instance.py session-check` exit `2` (`EX_BLIND`) and start no game when the Windows session query fails or omits `SESSION-OK`.
- **rw-game-up-refuses-session-zero-and-elevated.** `infrastructure/stevedesktop/rw_game.sh up` (for both game `a` and named game `b`) exits `3` before `steam_up`, `audio_arm`, or `Start-Process` when `game_instance.py session-check` refuses Session 0 or elevated/Administrator, and allows a non-elevated Session-1 desktop launch.
- **blind-diagnostic-names-session-zero-pid.** `game_instance.games()` parses `SessionId` from `pid|start|s<session>|cmd` (and keeps legacy `pid|start|cmd` readable with `session=None`). When a RimWorld process has an empty `CommandLine` and `SessionId == 0`, `game_instance.procs()` still raises `Blind` starting with `cannot read the command line of game pid [...]` and names Windows session 0.
- **another-instances-closing-game-keeps-its-owner.** A closing RimWorld reads an empty `CommandLine` before it leaves the list. When this process already read that game (same pid and creation time) with its command line, `game_instance.games()` keeps that owner, so another instance's stop does not blind this instance's `procs()` (testq `J20261214T152616Z-a5ee84`: Steve3's graceful stop blinded Steve2's launch wait on pid 43380). A game that neither this process nor a log header names, a reused pid with a new creation time, and a row with no creation time still read no owner and `procs()` raises `Blind`. `_SEEN` holds only the games of the newest list.
- **fresh-process-reads-a-closing-games-owner-in-its-log.** Each look of `rw_game.sh` is a new process that remembers no owner. For a game with an empty `CommandLine`, `game_instance.games()` reads the owner in the command line of that game's own log header: the log names the same pid and started at or after the process's creation (testq `J20261227T032701Z-6f1069.a24`: SteveH1's reload blinded Steve1's load wait on pid 79192). A log of another pid, a log older than the process, a row with no creation time and a game in Windows session 0 take no owner from a log, and `procs()` raises `Blind`.

## LIMITS

- None added: `windows_session()` reuses `_ps()` (`timeout=60` s in `src/RimMandrake/Utils/game_instance.py`).
