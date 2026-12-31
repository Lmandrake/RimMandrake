# Boundary for the line of asteroids round the terminator

Code: `src/RimMandrake/BiomesShell/Source/RM_AsteroidLine.cs` (the game side), `src/RimMandrake/BiomesShell/Source/RM_AsteroidLineKernel.cs`
(the geometry, with no game type), `src/RimMandrake/TerminalBiomes/Defs/AsteroidLine/RM_AsteroidLine.xml` (the numbers and the texts).
Selftest: `python3 src/RimMandrake/BiomesShell/selftest_asteroid_line.py`.
Live proof: `python3 src/RimMandrake/BiomesShell/prove_asteroid_line_live.py` (the caller holds the game).

The user, 2026-12-30: "Also, the asteroids should be shown to have been placed into rationalized orbits. They were being lined up for use, and all were
artifically brought here. They should orbit around the terminator so that each of them has a day and night side that's fixed, just like the planet, though a
few are out of that configuration (and it might not even be possible in Rimworld interface, not sure)."

The design (how many, why, which stand out of place, what can move) is `design.md` beside this page. How they look on the world map is `look.md`. The rubble round them, scenery
only, is `belt.md`.

## How it works

- The sun stands over one point of the planet. The line is the ring of tiles of the orbit layer from which that sun stands on the horizon or just over it.
  `RM_AsteroidLineDef` holds the count of the line and the places of the strays by longitude and latitude.
- A place is a tile. The kernel puts the count of ideal points at equal angles on the ring and takes the nearest lit tile to each.
- `RM_PlanetSunGeometry` (CreatureBehaviors) says whether the sun stands still and over which point. It is read by name. It is the one decider of the sun.
- The game adds asteroids by `WorldComponent_LocationGenerator`. A prefix of its `TryFindSiteTile` answers with a free place of ours. With no free
  place it answers "none", and the game adds none.
- A quest that sends the player to an asteroid takes a tile 1 to 3 orbit tiles from the colony (`QuestNode_Root_Asteroid`). A postfix moves the find onto the
  ring (each tile that the terminator crosses or touches) when the ring has a free tile inside the same 3 tiles, and otherwise leaves it. The game does not say
  which colony it took, so the new tile is 1 to 3 orbit tiles from each colony that is within 3 of the game's find.
- `RM_AsteroidLine.Arrange` puts the asteroids of a loaded world in order and fills the empty places. It is an act of the bridge for the
  hand-made save, never of play.

## ACCEPTS

- Mod Settings of Baroque Biomes: "Asteroids stand in a line round the edge of day" (`asteroidLine`, on).
- `jawa/static_call` on `RimMandrake.Biomes.RM_AsteroidLine`: `Info`; `Tiles` (each tile of the layer: id, longitude, latitude); `Arrange` with
  a comma list of ore defNames that no new asteroid may carry (an empty value bans none).

## DOES NOT SURVIVE

- A planet whose sun moves, or a game with no planet geometry def: the feature does nothing, and the game places asteroids as it always did.
- A world with less than full coverage: a place with no tile near it is left out.
- `Arrange` while transport pods fly to an asteroid that it moves: the pods find nothing there. Use it on a world where nothing flies.

## PROMISES

- **even-line.** On the real orbit tiles the places of the line are all different, and the angle between two neighbours differs from the even angle by
  less than one tile width.
- **fixed-low-sun.** From each place of the line the sun stands on the horizon or over it, and lower than one tile width.
- **next-rock-in-reach.** From each place of the line the next one is at most 3 orbit tiles away, which is the reach of a full transport pod.
- **strays-out-of-line.** Each stray stands at least 20 degrees off the ring, and at least one is on each side.
- **new-rocks-join-the-line.** What the game adds goes to a free place and never onto another object; with no free place nothing is added. The line fills
  evenly: each new rock takes the widest gap.
- **no-weather-in-space.** The Weather Suite puts no storm of the terminator and no aurora on a map in space.
- **quest-keeps-its-reach.** A quest asteroid is never moved farther than 3 orbit tiles from the colony.
- **off-is-the-game.** With the switch off, or with a sun that moves, the methods of the game run unchanged.
- **dll-built-from-source.** The committed DLL is built from these sources.
- Live: **the-game-fills-the-line.** The game's own generator, called in a loaded world, puts each new asteroid on a place.
- Live: **light-of-its-place.** On the map of an asteroid of the line the light of the sky is the same at four hours of the day, and it is the light of
  a low sun, with no weather of the ground; over the day side it is full light, over the night side dark. The game sets the sky of a map
  only when the update of each earlier map ends well. In a save whose colony map is broken the sky reads 0 and the row says UNMEASURED: the saves that the Map
  Table made before 2026-12-30 12:45 PST are broken so (`design/specs/2026-12-28-map-table/boundary.md`, the-copy-keeps-its-areas).
- Live: **survives-a-save.** After a save and a load each asteroid stands where it stood.

## COST

The places are computed once for each world, 43 searches over 2,432 tiles. After that the code runs only when the game adds an asteroid (at most once in 1.5
days of play) or an asteroid is selected.
