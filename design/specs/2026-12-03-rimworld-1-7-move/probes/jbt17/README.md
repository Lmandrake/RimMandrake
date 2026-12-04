# The JawaBench companion on a loaded 1.7 save, and two 1.7 games at once (SteveDesktop, 2026-12-04)

Item: RIMMANDRAKE_OPEN_JAWABENCH_TEST_TOOLS_ON_ONE_SEVEN_SAVES. Copy `probe17.py`, `run17.sh` and `logs_apart.sh` to
`~/jbt17/` on SteveDesktop. Run each under the game's driver lock, from the game's runner clone:
`python3 src/RimMandrake/rimflow/game_lock.py run Steve1 --for "<why>" -- bash ~/jbt17/run17.sh a <SaveName>`
(Steve2: `cd ~/rm/runner_b`, `run Steve2`, `run17.sh b <SaveName>`).

`run17.sh` stops the game, installs the staged companion from the lane inbox, composes Gimme Some Slack's small list,
and starts the game. Then `probe17.py` starts a quicktest map and reads the handshake. It runs 600 ticks and scans
Player.log for exceptions. It calls `jawa/mod_settings_fields` setField `request=colonists` on GimmeSomeSlackProbe.
Then it saves and loads the map as `<SaveName>` and repeats the reads.

## Readings (measured, 1.7.5028, companion d9c372db78, net10.0)

- Steve1 (`steve1_run1.log`): the quicktest map gives effectiveProfile test. After 600 ticks, Player.log holds 0
  exception lines. The setField is served (the probe answered `colonists`). The saved and loaded `JBT17_probe` gives
  handshake `save` JBT17_probe and effectiveProfile test ("the loaded save is not a listed canonical save"). The next
  600 ticks give 0 exception lines, and the setField is served. VERDICT PASS.
- Steve2, started while Steve1 ran (`steve2_run_beside_steve1.log`): the same reads give PASS, with save
  `JBT17_probe_b`.

## Two 1.7 games at once: the saves stay apart, the logs do not

- The saves stay apart. Steve1 saved to `C:\Users\sjlewis\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon
  Studios\Saves`. Steve2 saved to `D:\ClaudeWork\rimmandrake\instances\b\Saves` (`-savedatafolder` is honoured).
- The logs do not stay apart. 1.7 has no way to move Player.log:
  - `RimWorld.dll` `RimWorldWaylith.Bootstrap.ResolveLogDataRoot()` returns `SHGetKnownFolderPath(LocalLow)\Ludeon
    Studios\RimWorld by Ludeon Studios` (decompiled from 1.7.5028). No command-line argument changes it.
  - So 1.7 ignores both `-logfile` and `-savedatafolder` for the log.
  - `Waylith.dll` `Waylith.Logging.FileLog.StartLocked` deletes `Logs\Player-prev.log`. It then tries to move
    `Logs\Player.log` to `Logs\Player-prev.log`, and the move fails silently while another game holds the file. Then
    it opens `Logs\Player.log` with `FileMode.Create` and `FileShare.ReadWrite`, which truncates the file.
- Measured: before Steve2 started, the shared log was 265207 bytes with Steve1's port line 5174. After Steve2 started,
  the log was 200179 bytes and held only Steve2's port line 5175. `Player-prev.log` was absent. Steve1's log history
  was gone.
- After the truncation, both games wrote at their own offsets into the same file. The log was 377542 bytes after both
  games stopped.
- After that, `rimbridge_client.py --port 5174` for Steve1 said "no bridge token found". Game a's client finds its
  token only in Player.log. Steve1 could no longer be driven.
