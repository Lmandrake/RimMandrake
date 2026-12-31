# The line of asteroids round the terminator: what it is and why these numbers

The page of the code, its promises and its tests is `boundary.md` beside this page; how the asteroids look is `look.md`. The user's words stand there.

## What the game can do, and what this mod does

- **A place in orbit is a tile.** The orbit layer is a second ball round the planet with 2,432 tiles, each about 4.4 degrees wide. An asteroid is a world
  object on one tile, and the game draws its icon over the middle of that tile. The icon keeps one size on the screen at each distance of the camera.
- **An asteroid can stand on the terminator.** The sun of this planet does not move, so an asteroid that stands still over the terminator has one side that
  is always lit and one that is always dark. No new kind of orbit is necessary.
- **An asteroid could step along the ring, one tile at a time.** The game stores the tile and saves it. Three things speak against it. Pods and shuttles
  in flight look for the asteroid on the tile where it stood and lose it. A map that is open would change its place under the people on it. The
  picture would jump, because a smooth drift would part the icon from the tile that a ship flies to. And there is nothing to gain: each place
  of the ring has the same sun, so an asteroid that moves along it looks and plays the same.
- **So the asteroids hang still.** A thing that keeps its place over a locked planet is also the simplest thing to see and to plan a flight to.

## The ring

- The ring is the great circle that stands square to the sun line: over both poles and over the east and west ends of the planet.
- **40 asteroids stand in line, one each 9 degrees.** Five are too few to read as a line. 40 stand about two tiles apart: the eye joins them, each can be
  clicked alone, and a free tile lies between any two. The gaps are 6.9 to 10.7 degrees, because an asteroid takes the nearest whole tile, and no asteroid
  is more than 2.3 degrees off the terminator.
- **The line can be travelled.** The next asteroid is at most 2.5 orbit tiles away, and a full transport pod flies 3. Who has reached one can go round
  the planet along the line.
- The sun stands on the horizon of each of them, or up to 2.3 degrees over it. None has the sun under its horizon.
- **It stays clear of the war debris.** The broken rings (`design/specs/2026-12-30-world-map-effects/boundary.md`) lie from 1.46 to 2.36 planet radii out and lean by
  26 degrees. The asteroids stand at 1.30 radii, inside the inner edge. The two cross in the picture and never in space: the line is upright and even, the debris is
  tilted and torn. One was made on purpose, the other is what a war left.

- **The eye gets its thousands from the belt** (`belt.md`): rubble, gravel and dust round the 40, for the user's word of 2026-12-31 "There need to be WAY more asteroids".
  It is scenery. More places that one can fly to would touch each other on the screen, so the line keeps 40.

## The asteroids out of line

Three places stand outside the ring. The user asked for a few. Their places tell the story of the line. **PROPOSED, not yet ruled by the user:**

| place (longitude, latitude) | what it says |
|---|---|
| 47, 14: over the day side | it was on its way from the line down to the Rust Cathedral when the work stopped |
| -58, -22: over the day side | it was on its way from the line down to the Forge when the work stopped |
| 138, 24: over the night side | the Assailant threw it out of the line |

## What each kind is for

| kind | where it stands |
|---|---|
| Asteroid of the game (`AsteroidBasic`: rock, one ore, no people) | the 40 places of the line and the 3 outside it |
| Asteroid of a quest (`AsteroidMiningSite`, `OrbitalItemStash`) | 1 to 3 orbit tiles from the colony, as the game's quest text promises ("You can reach the asteroid with transport pods"). On the ring when a free ring tile lies in that reach, and otherwise where the game put it: the reach comes before the line |
| Wrecks, platforms, satellites | untouched: they are not asteroids and were not brought here by the builders |

**PROPOSED for later work:** the asteroid of the Mandalorian forge and the asteroid that hides the Rakatan gate each take a place of this line, so that they hide among 40
like them.

## In play

- The game looks for missing asteroids each 1.5 days and adds 20 when fewer than 20 stand. Each new one takes the widest gap of the line, and about one
  in 14 takes a place outside it. A world that begins with none has an even ring of 20 at once.
- When the player has mined an asteroid out and left it, the game removes it, and its place is free for a later one.
- With all 43 places taken the game adds none.

## The light on an asteroid

The light of a map comes from the place of its tile on the planet (One Direct Sun, `design/RimMandrake/standing_rulings.md`). That held for the orbit layer
already: the sun gives the same light at each hour, the light of a low sun on the line, full light over the day side, none over the night side. No code was
necessary for it. One thing was wrong: the Weather Suite put its storm of the terminator, with thunder and a letter about "this ground", on each asteroid map over the
terminator, and its aurora on those over the night side. Space has no weather, so the Weather Suite now leaves each map in space alone.

## The save

The five asteroids of the hand-made world stood anywhere: 71, 83, 83, 102 and 124 degrees from the point under the sun. `RM_AsteroidLine.Arrange` moves each to the nearest
place of the ring and lets the game's own generator fill the others. The names and the ores of the five stay. Plasteel and components are kept out of
the new ones, because plasteel is not an ore in this world.
