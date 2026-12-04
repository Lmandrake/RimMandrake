# Live proof: two RimWorld 1.7 games of one Windows user, each with its own Player.log (SteveDesktop, 2026-12-04)

Item: RIMMANDRAKE_RESTORE_SECOND_STEVE_GAME_ON_ONE_SEVEN_LOGS_COLLIDE. Code at 5b476464e3b5 (`log_route.py`), in a
sparse clone on SteveDesktop (`setup_clone.sh 5b476464e3b5`). Each phase ran under its game's driver lock:
`python3 src/RimMandrake/rimflow/game_lock.py run <Steve1|Steve2> --for "..." -- bash logs17_phase.sh <p1..p4>`.
`proof_logs.py` runs under Windows python (`python.exe`) and reaches the bridge with the endpoint that
`rimbridge_client.resolve_endpoint` finds (the port and the token from the game's own log).

## The four phases (`run2_four_phases.log`), RimWorld 1.7.5028 on both games

- p1, Steve1: `rw_game.sh up --wait`. "log route: Logs -> ...\Logs.a; its log opened after 1 s", bridge on port 5174
  after 45 s. A quicktest map; 60 ticks served. Steve1's own log: `Logs.a\Player.log`, 202920 bytes, port 5174, 1
  `Bridge token:` line, 0 lines that name `instances\b`.
- p2, Steve2 (restarted while Steve1 ran): "log route: Logs -> ...\instances\b\Logs; Logs -> ...\Logs.a again; its
  log opened after 1 s", bridge on port 5175 after 39 s. A quicktest map; 60 ticks served. Steve1's log after Steve2's
  start: still 202920 bytes, mtime 21:42:23Z (not truncated). Steve2's old log rotated to its own
  `instances\b\Logs\Player-prev.log`.
- p3, Steve1 driven after Steve2's start: endpoint port 5174, token from `Logs.a\Player.log`; 60 ticks served.
- p4, Steve2 driven: endpoint port 5175, token from its own log; 60 ticks served.
- Readings at the end: Steve1's log: `on port 5174` 1, `Bridge token:` 1, `on port 5175` 0, `instances\b` 0. Steve2's log:
  `on port 5175` 1, `on port 5174` 0, `Bridge token:` 0. Junction `Logs -> Logs.a`, no lock left.

VERDICT: PASS. Both games were served through their whole lives, and neither log holds the other game's lines.

## Again after the fresh reader's repair (`run3_after_reader_repair.log`, code at c3815dcf198)

The fresh reader of 5b476464e3b5 repaired `log_route.py`: a window now ends only on a change of the log's identity
(device, inode, mtime, size) since the start, and the lock is taken by an atomic rename of an owner folder. The same
four phases: every phase served; Steve1's log kept its 218558 bytes across Steve2's start; the readings at the end:
Steve1's log 5174=1, token=1, 5175=0, instances_b=0; Steve2's log 5175=1, 5174=0, token=0. VERDICT: PASS.

## The first run (`run1_one_game_by_mistake.log`)

The first script nested both locks; `game_lock.py run Steve2` aims the environment at Steve2 (RM_GAME_INSTANCE=b), so
every step drove Steve2 and Steve1 never started (APPARATUS FAULT, the script's). It still read the Windows half:
the real `Logs` folder (the shared log of the earlier probe, 377542 bytes) became `Logs.a` with its file, `Logs`
became a junction (`mklink /J` from WSL), Steve2's log opened in `instances\b\Logs` after 1 s, and the junction
pointed at `Logs.a` again.

## Offline readings on Archmagi (`kf.ps1`, `junc.ps1`, scratch folders, no game)

- `USERPROFILE` and `LOCALAPPDATA` overrides do not move `SHGetKnownFolderPath(LocalLow)`.
- A file opened through junction `Logs -> A` keeps taking writes in `A` after the junction is remade as `Logs -> B`; a
  `FileMode.Create` open through `Logs -> B` lands in `B` (A read `a1,a2`, B read `b1,b2`).
- A real folder that holds an open file cannot be renamed ("Access to the path is denied").

## Not run live

- Archmagi (ArchBig with ArchSmall on 1.7): ArchSmall stays on 1.6 for Ignition, and ArchBig was not touched. Offline
  only: `selftest_log_route.py`.
- A named game's start refused while game a holds a real `Logs` folder: offline only (a planted rename refusal).
