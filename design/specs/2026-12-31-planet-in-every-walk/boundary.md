# Boundary for the painted planet in every walk: the world key shows Ash'karr, in each game that he is in

Design Version 0.1.0.

Code: `src/RimMandrake/Utils/painted_planet.py` (builds the mod from main, puts it into a game and a list), `src/RimMandrake/Utils/short_hash.py`
(the numbers of a save back to names), `src/RimMandrake/PaintedPlanet/Source/PaintedPlanet.cs` (puts the planet into a debug game),
`src/RimMandrake/PaintedPlanet/Source/PlanetFile.cs` (reads the planet), `src/RimMandrake/PaintedPlanet/prove_painted_planet_live.py` (the live proof).
The step in HanSolo: `harness/painted_planet.sh`. `harness/huge_things.sh` calls it for a run of a biome, the run's own `tools/deploy.sh` calls it for the
other runs (a review is copied from its builder run, with that line), and the start of a walk calls it. A walk save made on a random planet by a run that
has neither line is refused by `harness/walk.py signs`.
Selftest: `python3 src/RimMandrake/Utils/selftest_painted_planet.py`; in HanSolo `python3 harness/selftest_painted_planet.py`.
Live proof: `python3 src/RimMandrake/PaintedPlanet/prove_painted_planet_live.py` (it needs a game that the caller holds, in a debug colony made with the mod).

The user, 2026-12-31: "Can I ask you simply to push the currently best worldmap to main so I could review it in any future game I happen to be in?
We need to skip all this "preparing a walk for you" waiting. I notice Asteroids: look. Can I just do that in any future game please?"

## What was wrong

- The map was on main, and no walk could show it. Each walk save of HanSolo starts as a debug colony, and the game gives a debug colony a random
  planet of 119,904 tiles. All 45 newest saves of the two Archmagi games were read on 2026-12-31: only the saves named ASHKARR stood on Ash'karr.
- The walk lists are small. They do not load Baroque Biomes, which draws the world map.

## Why Baroque Biomes is not put into the walk lists

- It holds main's build of each biome. A walk shows him a new build of one biome. Both in one list would put main's older biome, or its older code,
  under the biome that he is there to judge.
- It is 1.3 GB. The mod here is about 180 MB on the disk, and its big pictures load only when the world map opens.

## What a person sees

- The world key shows Ash'karr as Baroque Biomes draws it: the look from orbit, the signs of the marked places, the names of lands and seas, the
  towns, the line of asteroids, the sun that stands still.
- The map of the walk stands on Ash'karr. Where the list brings a biome of the planet, `make_site.py` finds its place on that biome's own land.
- A tile text, a landmark and a settlement read as in the campaign. A land whose mod is not in the list is a bare plain of sand under a clear sky, if
  somebody settles there.

## How it works

- `painted_planet.py` reads one git ref (`origin/main`) and never a working tree. The planet is the save that `planet.start_savegame` of
  `infrastructure/state/canon.yml` names. So a new map arrives in the next game that starts when main holds it, with no act by anybody.
- It copies the world map's code, shaders, pictures and looks as they are. For the biomes, mutators, landmarks and peoples that stand on the planet it
  writes bare defs: the words, the picture and the world map's fields, with no plant, animal, raid, caravan or code of their mods.
- The mod stands in front of our first mod in the list. A def of a later mod wins, so a run's own biome, people or mutator is the real one.
- A list that loads Baroque Biomes needs the mod too, for a debug colony there stands on a random planet. `LoadFolders.xml` then leaves out the world map's
  code, its shaders and its marks, which Baroque Biomes brings, and the mod puts in the planet alone.
  Read on NomadH3 with the list of the Mind Pillar run, 2026-12-31: all tiles, 52 lands, 95 towns and 43 asteroids, in 38 ms, and the same 32 errors in the
  log as without the planet. On 5 coast tiles Baroque Biomes adds its own mark `RM_SeaCoast`, so the live proof says NOT THE SAME there and names them.
- The mod is kept by the hash of the files that it is made of. With nothing new on main a start builds nothing and copies nothing.
- In a debug game the mod sets the size of the globe (coverage 1, 7 subdivisions, 21,872 tiles), then writes each tile, road, river, landmark, name,
  town and asteroid before the game counts its paths.
- The save holds the hash of its planet. When a game is loaded with a newer planet in the mod, the planet is brought up to date; a tile on which the
  player or a quest has something stays as it was, and the asteroids stay where they were.

## PROMISES

- **a-walk-list-that-lacks-the-planet-is-red.** `painted_planet.py check <ModsConfig.xml>` ends 1 on a list that does not show the planet, and the start
  of a walk says it. A list that cannot be read ends 3.
- **the-mods-of-the-list-win-over-the-planet.** The mod stands behind the game and in front of our first mod. Beside Baroque Biomes it brings no second
  world map code.
- **a-start-with-nothing-new-copies-nothing.** No file of the game and no list is written again.
- **the-start-of-a-walk-brings-the-planet-up-to-date.** `refresh` puts the newest planet of main into a game whose list names it.
- **no-other-list-changes.** A list with the switch off and, at `refresh`, a list without the mod stay as they are.
- **a-build-that-fails-puts-nothing-in.** It says why, leaves the game and the list, and does not stop the deploy of a run.
- **each-def-on-the-planet-comes-with-the-mod.** Each biome, mutator, landmark and people of ours that stands on a tile has a def, and no def asks for the
  code of a mod that is not in the list.
- **canon-names-the-newest-world-save.** A new world save of the repo that `canon.yml` does not name is red at `./publish`.

## Promises that only a game shows

`prove_painted_planet_live.py` reads them in a running game.

- The game holds each tile, land, town and asteroid of the planet; the same after a save and a load; the same after a newer planet.
- No other game changes. A world that this mod did not make has no mark, and nothing is written into it. Walk saves from before stay as they are.
- It never ships: `src/big_mods.json`, `never_shipped`.

## What it costs (measured 2026-12-31)

| what | with the planet | without |
|---|---|---|
| start to the new game, NomadH1, four pairs | mean 31.4 s (28.7 to 37.0) | mean 30.5 s (28.5 to 31.7) |
| start to the bridge, Steve2, with pictures | 73 s, 48 s | 69 s |
| colony map, Steve2, median of 235 frames, four places for each start | 16.7 to 20.3 ms | 17.0 to 21.1 ms |
| world map, Steve2, median of 235 frames | 16.7 to 24.7 ms | not measured |

- The frame is capped at 60 a second (16.7 ms), and other games ran on the machine. So a cost below some milliseconds cannot be seen in these readings.
- The planet is put in within 35 to 151 ms. A deploy with nothing new on main takes 2 to 5 s. The first deploy of a game copies about 177 MB once.

## The switch

`RM_PAINTED_PLANET=0` in the environment of a deploy leaves the list as it was: a run whose test needs a random planet sets it.

## If it breaks

- He presses the world key and sees a planet with other names: the list lacks the mod. Look at the lines `painted_planet:` of the deploy and run `check`.
- The log says `[Painted Planet] off` or `could not be put in`: the cause stands in the same line.
- `the planet holds ... def(s) that no list of its tiles names`: a new save holds a def that no dump in `world/map_table/` names. Dump the planet with
  the Map Table.
