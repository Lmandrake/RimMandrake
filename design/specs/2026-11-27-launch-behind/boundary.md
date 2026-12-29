# BOUNDARY: a game that we launch opens behind his windows, takes no focus and is silent; a game shown to him is heard, Design Version 0.2.0

Code: `src/RimMandrake/Utils/launch_behind.py` (all of it); `src/RimMandrake/Utils/game_sound.py` (all of it); `src/RimMandrake/Utils/focus_probe.py` (`windows_check`, `judge_windows`, `guards_check`, `judge_guards`); `src/RimMandrake/Utils/game_instance.py` (`fire_a`,
`_fire_a`, `_launch_a`, `launch`, `_launch_named`, `silence_prefs`, and `--front` in `main`); `src/RimMandrake/Utils/walk_stage.py` (`guard_off` and the READY line);
`src/RimMandrake/rimflow/control.py` (`_guard_resume`, `_guard_pause`, and the guard lines of `switch`);
`src/RimMandrake/rimflow/driver_lock.py` (`_owner_acquired`, `_owner_released`, `_silence`, `acquire`, and `release`); `src/RimMandrake/rimflow/game_lock.py`
(`game_of_lock`).
Item: `RIMMANDRAKE_LAUNCH_GAME_BEHIND_HIS_WINDOWS_IT_STEALS_FOCUS`, written 2026-11-27. The owner, that night: "When you
launch Rimworld for testing, can you launch it not as the most foreground window? It's very distracting to have it steal
focus and be in front all the time."
Each promise has a test of its name in `src/RimMandrake/Utils/selftest_launch_behind.py`, which also runs the path
promise on planted faults and fails unless each fault turns it red. The live behaviour is tested by
`src/RimMandrake/Utils/focus_probe.py` (section LIVE). This page covers only these parts of the files named.

## ACCEPTS (the only inputs this is built for)

- **a-launch-on-archmagi.** A start of ArchBig (Steam's URL, or the direct start when Steam will not) or of a named game
  (ArchSmall) through `game_instance.launch` or `game_instance.fire_a`, from WSL, with `powershell.exe` and WMI
  (`Win32_Process.Create`) reachable.
- **a-front-reason.** `front="<reason>"` on `launch` / `fire_a`, `--front "<reason>"` on the CLI, or
  `RM_LAUNCH_FRONT="<reason>"` in the environment. Any non-blank text is a reason.
- **a-hold-on-a-game.** `./pipe off game:<name>` and `./pipe on game:<name>`, the release of an OWNER bridge lock
  (`driver_lock.release`), and the READY step of `walk_stage.py`. Owner, 2026-12-05: "I like that you made the background
  guard. Just please update the machinery to understand a human walk review needs it off, and it should resume once the
  walk is complete and the game is released." A hold is per game window. Owner, 2026-12-22, while ArchSmall was held for
  his walk: "[Please make testing non-walk games be in the background again, they're appearing over my windows]".

- **a-game-shown-to-him.** The window of a game that is held for him comes to the front. The user, 2026-12-29: "Please enable
  game sound when walks are being shown to the human, then disable it again when automated testing is in place please. Same
  rules as foreground vs. background for game windows. But always keep game music off."

## DOES NOT SURVIVE (not promised)

- **two-walks-that-he-has-both-seen.** The sound goes on when the window first comes to the front, and stays on until the walk
  ends. When he goes from one walk to another, both games are heard.
- **the-music-of-the-metal-hell.** One music sequence of the Anomaly expansion (`MetalHell`, `overrideVolume` 0.6) plays at a
  part of the master volume, whatever the music volume says (`MusicManagerPlay.CurVolume`). It plays only on the metal hell map.
- **a-volume-that-he-sets-himself.** In a walk he can open the music, or close the sound, in the game's options. Nothing sets it back
  before the walk ends. A game that he starts and plays with no hold keeps what he sets until its next start.
- **a-claim-from-Windows-Python-or-an-older-snapshot.** Such a claim does not silence a game that a killed walk left loud. The end of the
  walk, its release, the next claim of this build or the next start does.

- **steve-desktop.** `infrastructure/stevedesktop/rw_game.sh` starts Steve1 and Steve2 its own way. Nothing here touches
  those games.
- **a-flicker-of-milliseconds.** Windows fires a foreground event for a new game window even when the start does not
  activate it, and Steam's "Launching..." window takes the foreground for a moment. The guard undoes each within about
  0 to 30 ms (MEASURED 2026-11-27). A keystroke that he types inside those milliseconds can reach the game. The probe
  counts such flickers beside its verdict.
- **a-steal-after-the-guard-ends.** The guard ends 120 s after the bridge's start line, when the game exits, or at its
  bounds. A window that the game opens after that is not guarded. The measured map load took no focus (2026-11-27).
- **his-click-on-a-game-while-it-loads.** Until the guard ends, a click that he makes on the new game's window is put
  back like a steal, and so is a click on the other game that he makes with no input in the second before it (a click
  is input, so this does not happen in practice). He can bring the game forward after the guard ends, or launch with a
  front reason.
- **a-steam-window-that-he-opens-while-a-guard-runs.** A new Steam window is put behind like a game's, also while a game
  is held for him.
- **another-run-launching-at-the-same-time.** While a guard runs, a game window that another run's launch opens is a
  new watched window too, and is put back. A Steam start of ArchBig at the moment another run starts ArchSmall can be
  taken by Steam as ArchSmall's start (seen once, 2026-11-27: "no ArchBig process 120 s after the launch"); that is the
  launch route's, not this page's.
- **the-forty-five-minute-lapse.** His OWNER lock lapses by time after 45 minutes. A lapse is no act and fires no event,
  so the guard stays off until `./pipe on game:<name>` or an explicit release of the lock.
- **a-guard-from-before-this-build.** A guard that started before this build reads no hold file. A walk on its game is
  then NOT READY (`pausing`), and the guard ends by its own bounds.
- **a-pause-with-no-hold.** A walk's pause (a hold file that no `pipe off` made) stays until `pipe on`, an OWNER release,
  or the guard's own end.
- **the-window-is-sunk-again-at-the-resume.** At the resume the guard takes the window in front as its "previous window",
  unless that is the game's own. A game window that is in front at the resume can be put back at the guard's next
  foreground event of the game, and a new window of the game is sunk again. Not tested live.
- **a-hold-that-hands-the-held-game-the-focus.** When Steam's "Launching..." window closes and Windows hands the
  foreground to the game that is held for him, the guard leaves it there: it never takes the foreground from that window.
- **a-guard-of-an-older-build.** A frozen tools snapshot of before 2026-12-22 starts a guard that a hold on any game turns
  off for every game. The two builds read each other's hold files and lines, and their scripts have different names.
- **the-bridge-marker-of-one-seven.** The 1.7 bridge writes no `STARTUP_TIMING phase=bridge-start.total` line, so a guard
  that no hold ends runs until its own game ends or to its bound (`BOUND_S` 3600 s). Unfixed here: the guards undid steals of
  1.7 games many minutes after the main menu (logs of 2026-12-03 to 2026-12-22), so an end at the menu would lose them.
- **two-guards-that-disagree-on-a-hold.** Guards whose hold files name different games each lift the other's game window.
  They then act once a second, not at each poll. Which of the two games is above the other is not promised.
- **a-game-of-an-unknown-folder.** A guard counts a new game process whose folder is of no known game, or cannot be read, as
  its own, and so ends later than its game, at the latest at its bound.
- **a-windows-that-refuses-the-restore.** When Windows refuses the plain call, the Alt tap and the thread attach, the
  game keeps the foreground; the guard's log line reads `"ok":false`. After half a second of refusals the guard tries once a
  second.

## PROMISES (each one is owed a test of the same name)

- **every-start-goes-through-guarded.** In `game_instance.py` each launch act (a call that carries `STEAM_URL`, or the
  `_ps` call of a function that builds a start of `GAME_EXE`: `launch_behind.start_script` or a `Start-Process`) runs inside a `launch_behind.guarded(...)`
  argument, or in a private function reached only through one; no public function reaches a launch act outside it. No
  other file under `src/RimMandrake` starts the game itself.
- **the-guard-is-up-before-the-launch-fires.** `guarded` starts the guard and waits for its READY before it calls the
  launch, so the game's first window already meets the guard.
- **a-front-reason-starts-no-guard-and-says-why.** With a front reason, `guarded` starts no guard, calls the launch, and
  its note names the reason.
- **a-direct-start-shows-the-window-without-activating-it.** A start that this code makes itself (ArchBig's direct start,
  a named game) runs `RimWorldWin64.exe` through WMI (`Win32_Process.Create`, `start_script`) with `SW_SHOWNOACTIVATE`, so its first window is shown and
  not activated; with a front reason it uses `SW_SHOWNORMAL`. Steam's own start of ArchBig is not ours to shape: there
  the guard alone acts.
- **a-guard-that-cannot-start-never-stops-the-launch.** When the guard cannot start or gives no READY, the launch still
  runs, and the note says `COULD NOT START` or `no READY`.

- **a-guard-ends-with-its-own-game.** A guard is handed the letter of the game that it was started for, and ends when that
  game's new processes have ended, whatever other games run. It tells a process's game by its install folder. Danger: guards
  that waited for each other's games were six for three games, and used 3 of Guardian's 18 threads (MEASURED 2026-12-22).
- **a-guard-costs-almost-nothing.** A guard uses less than 0.05 of a processor core after its first 5 seconds. Its loop lists
  the machine's processes every 2 s until its game is seen and every 10 s after, reads only the new part of the game's log,
  waits without a spin, and never repeats a refused restore or a sink among game windows at each poll. Its end line carries
  `life_ms`, `cpu_ms` and `first_5s_cpu_ms`.
- **the-pauses-never-leave-a-game-in-front.** Only the sink of a game window that is above other game windows, and above no
  other window of his, can wait. When his previous window has closed, his highest window on screen gets the foreground.
- **a-hold-is-per-game-window.** While game A is held for him, a guard keeps every other game, and Steam's new windows,
  behind his windows. A's window is one of his windows: the guard never pushes it, never takes the foreground from it, and
  lifts it with his others above a new game, also when A opens after the guard started. With both games held, neither is
  pushed. The guard tells a window's game by the install folder of its process; a game window that it cannot tell apart is
  left alone while any hold stands, and so is every window when the hold file does not read.
- **the-guard-is-off-while-held-and-back-at-the-release.** While a game is held for him (`pipe off game:<name>`, his OWNER
  hold) each guard is off for that game: it undoes no steal of it and sinks no window of it, and it logs one `pause` line
  that names the held games as the acknowledgement. At `pipe on game:<name>` or the release of his OWNER hold, when the
  game still runs and no other hold keeps it, the guard is back for that game and logs a line without it (`resume` when
  no game is held). A guard that has ended or is gone is not resumed.
- **a-per-game-guard-answers-for-its-games.** `pause` of a game reads OFF only when the guard's last line names that game;
  a release of one of two held games is back for that one alone.
- **a-guard-started-on-a-held-game-starts-off.** `start_guard` reads the hold of each local game, writes the held ones into
  the hold file before the spawn, and adds them to the file of each live guard; the note says which game the guard is on
  for and which it leaves alone.
- **builds-never-share-a-script.** The guard's C# and PowerShell files carry the hash of their text in their names, so
  another clone or snapshot never swaps the code between the write and the start.
- **the-hold-readings-never-turn-unknown-into-an-answer.** A hold, a guard or a process that could not be read is
  `unknown`, never `free`, `paused` or `gone`: no resume, no READY, and the note says `COULD NOT LOOK`.
- **the-hold-hooks-fire-at-the-release.** `control.switch` on `pipe on game:<name>` and `driver_lock.release` of an OWNER
  lock call the resume, print its line, and break no release when the resume fails.
- **a-walk-is-not-ready-while-the-guard-is-on.** `walk_stage` pauses or ends the guard of its game before READY; READY
  names the guard's state, and a guard that is `running`, `pausing` or `unknown` makes the walk NOT READY (a Stop).
- **lifting-his-windows-never-sets-topmost.** `RmWin.Sink` skips `WS_EX_TOPMOST` windows when choosing `hWndInsertAfter`
  (`LiftAnchor`, falling back to `HWND_TOP`), skips already-topmost windows when lifting, and clears accidental topmost
  with `HWND_NOTOPMOST`, so lifting his windows never pins his terminal or any other window always-on-top.
- **a-test-never-reaches-a-live-guard.** In a test process (`test_process.under_test`) the guards' folder is a folder of
  the test, so a test's `pipe off game:<name>` or OWNER claim turns no live guard off.
- **a-launch-under-a-hold-spares-the-held-game.** `guarded` for a game that is held for his look starts no new guard
  and pauses every already-running live guard for it; launching the other local game while one is held starts a guard that
  keeps the launched game behind and leaves the held one alone, and tells the live guards; `pipe off game:<name>` (`control.switch`) and an OWNER lock acquire (`driver_lock.acquire`)
  pause live guards immediately without failing the act when a guard errors.
- **a-shown-game-is-heard-and-its-music-never.** `game_sound.py on` opens the master (0.8, the game's own default) and each of the
  game, ambient and UI volumes that stands at 0; a volume above 0 is his own choice and stays. Music goes to 0 before the
  master opens, and when it does not, the master stays closed. `off` closes the master first. Each act reads all five volumes back. Each act sets
  `Verse.Prefs` in the running game and writes no file.
- **only-a-game-held-for-him-is-heard.** `shown` turns the sound on only when `hold_state_of` reads `held`: `free` and `unknown` stay
  silent. The mark `<driver lock>.sound` stands before the sound goes on, and goes away only when the silence has read back or the game does not
  run. `silence` with no mark makes no call. One act on a game's sound runs at a time.
- **the-sound-waits-for-the-window.** `follow` turns the sound on when a window of the held game is the foreground window, once for each
  process of the game. A walk behind another window is silent until then. A bridge that is not up yet is asked again. `follow` ends at the
  release. The holder of `/home/mandrake/hansolo/harness/walk.py` and the READY step of `walk_stage.py` start `follow`.
- **every-start-is-silent.** `guarded` writes master 0 and music 0 into the Prefs.xml of the game before the launch fires, on every route
  (behind, front, held, headless): a game that crashed or was killed in a walk starts silent. A write that fails never stops the
  launch, and the note says so.
- **the-next-claim-silences-a-game-that-a-walk-left-loud.** `resume` (the release of his hold) and the claim of any other seat turn the sound
  off when the mark stands and no hold for him does. A claim never fails on the sound.

## LIVE (tested by `focus_probe.py run --game <game>`, not by the selftest)

- The window that was in front before the launch is in front at each sample (about ten a second), from the launch
  command through the main menu and one map load. A foreground event of the game that is undone within 50 ms is a
  flicker, counted beside the verdict; a sample that lands inside a measured flicker is that flicker.
- No new game window sits above a window that was on screen at the start, at any sample, except inside a measured
  flicker: a show of the new window and a reading with nothing above his windows, both within 50 ms.
- The hold per window, with no game (`focus_probe.py windows`): five cases on two small test windows that push themselves
  forward (guard off, one held, the held one opened after the guard, both held, none held).
- Each guard's end and cost, with no game (`focus_probe.py guards`): two guards, two stand-in games; each guard ends within
  5 s of its own game while the other runs, and uses less than 0.05 of a core.
- The sound, with a running game: `launch_behind.py sound <game>` prints its five volumes; `sound-on`, `sound-off` and `sound-follow <game>`
  are the acts.
- The game still draws: a bridge screenshot after the map load, taken while the game is behind, has content.

Later lists beside this page: `polish.md`.
