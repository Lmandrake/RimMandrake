# BOUNDARY: the headless games, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/game_names.py` (`HEADLESS`, `ALL`, `is_headless`, `headless_on`),
`src/RimMandrake/rimflow/game_wait.py` (`resolve`, `drop_places`, `_held_by_job`),
`src/RimMandrake/rimflow/game_lock.py` (`query_headless`, `_query_main`),
`src/RimMandrake/Utils/game_instance.py` (`_launch_named`),
`src/RimMandrake/Utils/launch_behind.py` (`guarded`, its `windowless` case),
`src/RimMandrake/Utils/rimbridge_client.py` (`_picture_refusal`),
`src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHeadless.cs` and `JawaBenchHeadlessCore.cs`.
Item: `RIMMANDRAKE_MORE_TEST_GAMES_MEASURE_IDLE_HOLDS_ADD_A_HEADLESS`, written 2026-12-23. The user, 2026-12-23
7:03 PM PST: *"We are deeply struggling waiting for live games for the current HanSolo-style build process."*
Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_headless_games.py`; the last one has its test in
`src/RimMandrake/bridgetools/TpsMathSelfTest/UnitsHeadless.cs`, run by `src/RimMandrake/Utils/selftest_tps_record.py`.

A headless game is a RimWorld 1.7 game that the engine's own switch `-Headless` starts with no window, no graphics
device and no sound. Its simulation, its saves, its log and its bridge work. A headless game draws nothing.

## ACCEPTS (the only inputs this is built for)

- **the-names-steveh1-and-steveh2.** (NomadH1, which runs on the user's laptop, has its own page: `nomad_boundary.md`.) In any letter case, their letters `h` and `i` on Guardian, and their bridge keys
  `stevedesktop.h` and `stevedesktop.i`.
- **rimworld-1-7.** The switch belongs to the 1.7 engine. A 1.6 install has another one (`-batchmode -nographics`).

## DOES NOT SURVIVE (not promised)

- **a-picture-made-inside-the-game.** Mod code that reads back a texture that the graphics card drew gets nothing.

## PROMISES (each one is owed a test of the same name)

- **a-headless-game-is-claimed-by-name-through-the-same-lock.** `game_lock.py claim SteveH1`, `query`, `wait` and
  `release` work as for Steve1, on the lock file `instances/h/DRIVER_LOCK.json`; its port is 5181 (SteveH2: 5182), and
  no other game has that lock, port, folder or log.
- **no-asker-for-any-game-gets-a-headless-one.** `game_names.GAMES`, `letters_on`, `names_on`, `keys_on`,
  `game_instance.instances()`, `game_wait.wanted()` and `game_lock.query_all()` hold the windowed games only. Danger: a
  run that needs a picture is given a game that draws nothing.
- **query-all-shows-the-headless-games-apart.** `game_lock.py query all` prints each headless game of this machine whose
  install is complete (`prepare` ended), marked `no pictures`; `--json` gives them under the key `headless`, never under `games`.
- **a-headless-start-has-the-engine-switch-and-no-window-switch.** The start of `h` and `i` carries `-Headless` and
  `-NoCrashDialog` and no `-screen-` switch, and starts no window guard; the start of every other game is unchanged.
- **a-headless-start-puts-off-the-autosave.** `prepare` writes `autosaveIntervalDays` 10000 in the Prefs.xml of a headless
  game, and leaves the value of every other game. Danger: the engine's autosave is a long event that waits until its window
  was drawn; a headless game draws none, so it stood still for good on day 14 (NomadH3, 2026-12-24, twice).
- **a-picture-call-to-a-headless-game-is-refused-by-name.** `rimbridge_client` refuses a screenshot or a render call to
  port 5181 or 5182 before it is sent, and names a windowed game as the repair. The same call to another port passes.
- **headless-idle-frame-is-paced-and-busy-frame-is-not.** An idle frame of a headless game sleeps to the 60 fps mark, and a
  frame that worked for 8.3 ms or more is followed at once, so a tick run keeps its speed. Danger: the engine's headless
  loop has no frame rate cap, and SteveH1 used one whole core at the menu.
- **a-headless-game-finishes-a-gravship-flight.** `jawa/gravship_launch` on a headless game lifts the ship with no picture
  and no cutscene, the map of a new tile is made with no drawn window, and `jawa/gravship_land` sets the ship down, on a
  new map and on a map that already stood (there it needs x and z). Danger: the take-off waits for a picture and the new
  map waits for a drawn window, so the flight stood still for good (SteveH1, NomadH1, 2026-12-24), and a run waited hours
  for a game with a window. Seen on NomadH6, 2026-12-24: flights to its own tile, to a new tile and back.
