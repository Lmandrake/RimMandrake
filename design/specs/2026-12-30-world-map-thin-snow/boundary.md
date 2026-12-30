# Boundary for the thin snow on the cold land of the world map

Code: `drifts()`, `dusting()`, `heightBeside()` and `upwindOf()` of `src/RimMandrake/TerminalBiomes/1.7/Shaders/RM_WorldLookGround.frag.glsl`, `RM_ThinSnow`
of `src/RimMandrake/BiomesShell/Source/RM_WorldLookTable.cs`, `Snow()` of `src/RimMandrake/BiomesShell/Source/RM_WorldLooks.cs`, the `<snow>` rows of
`src/RimMandrake/BiomesShell/WorldLooks/looks.xml`, `under_snow()` of `src/RimMandrake/BiomesShell/world_look_colours.py`,
`src/RimMandrake/BiomesShell/prove_world_thin_snow_live.py`.
Selftest: `python3 src/RimMandrake/BiomesShell/selftest_world_thin_snow.py`.
Live proof and pictures: `python3 src/RimMandrake/BiomesShell/prove_world_thin_snow_live.py` (it needs a game with pictures, held by the caller).
The looks it lies on: `design/specs/2026-12-29-world-map-look/boundary.md`.

The user, 2026-12-30: "I did like the white snow dusting over the landscape before, it was just too thick and obscured the biome. Putting some
back would be welcome."

## What the user saw before

It was no snow. From 2026-12-30 02:54 (`2f53729cb2c`) to 09:59 (`e9cfca9c9a7`) the high ground of the Sleeping Ice, the Blue Desert and the Umbra
wore one pale rock colour (150,160,172), so white hills covered the whole dark side and hid which biome was which. It went when each biome got a rock of
its own, because the user could not tell the Blue Desert from the Umbra.

## How it works

- The snow begins where the mean temperature of a tile is -4 C and is whole at -45 C, so the day side and
  the lit side of the edge of night have none, and no line of tiles or of a biome shows: the cold is a number of each vertex, softened across the
  triangles.
- The wind of the night blows along the ground to the point under the sun and strips the slopes that face it. The snow stays behind the
  ridges, on the heights and in the hollows, in torn patches, with bare rock between them and the colour of the biome through it.
- The snow thins out along the ridges and gullies that the picture shows and, seen from near, in fine streaks along the wind. Before that it ended in soft
  round patches, and a judge called them cotton.
- The strength of Mod Settings multiplies how much the snow hides and spreads the patches. The snow is mixed into the colour of the land before the
  light and the haze of the look, so it takes the tone of the look. It is part of the shader of the ground: no picture, no layer and no effect is added.

## What it costs

- One frame of the ground, drawn offline with the shader of the game (3440 x 1440 pixels, four samples, From orbit and Painted relief, the best of nine):
  0.1 to 0.5 ms more on the dark side, of 3.0 to 3.7 ms. On the day side the shader leaves the snow out. A frame at 60 pictures a second has 16.7 ms.
- No picture and no memory. A change of the strength sets one number on each material of the ground (232 on our planet).
- The ground shader now holds 512 bytes of numbers, the most that a material of the game takes (`MaterialLayout.MaxUniformBytes`). `cover`, `bare` and
  `flat` therefore travel in the free fourth places of `_HillsMean`, `_MountainsMean` and `_Coast`. With one number more the whole planet is pink.

## ACCEPTS

- Mod Settings of Baroque Biomes, "Thin snow on the dark side": `worldThinSnow`, 0 to 2, shown as 0 to 200 %. It ships at 100 %. Seen only while a look is chosen.
- `RM_WorldLooks.Snow("0..2")` by the bridge (`jawa/static_call`). `RM_WorldLooks.Info()` says the strength.
- A biome of another mod: the snow asks for the temperature of a tile, never for its biome.

## DOES NOT SURVIVE

- RimWorld 1.6 and the choice Today: no look is drawn, so no snow.
- A look with no `<snow>` row, or with a number missing in it, cannot be drawn: the look of today comes back, with one error.

## PROMISES

- **the-snow-lies-on-cold-land-only.** Snow lies by the mean temperature of the land: none at 0 C and warmer, none on a sea, all of it at -45 C and colder,
  with a soft rise between. The live proof reads the same in a game: 100 % whitens 5 to 60 % of a cold view, the Fever Wood stays as it was.
- **the-wind-leaves-it-behind-the-ridges.** The side of a ridge away from the wind, a height and a hollow hold more snow than a slope in the wind, which holds none.
- **the-heights-are-those-of-the-picture.** The snow reads the heights from the same parts of a picture that are drawn there, also while two parts melt into
  each other from orbit. Without that, straight steps cross the snow.
- **none-thin-or-strong-at-once.** The strength is saved, reset, kept through a redraw, and drawn at once with no redraw.
- **two-biomes-stay-apart-under-the-snow.** At 100 % no two land biomes that touch on cold ground fall under the floor of colour distance that they keep
  without snow. `under_snow()` of `world_look_colours.py` computes it at the temperature of their coldest borders. At 200 % some do: that is the
  choice of the player.
- **the-live-proof-can-fail.** The judge of the live proof reports no snow, a thick cover, snow on the hot side, a strength that does nothing, a picture that
  does not come back, and a strength that draws the planet again.
- Live: the first and the fourth promise are read in a game in each look: 100 % whitens 5 to 60 % of a cold view, 200 % more, the Fever Wood stays as
  it was at each strength, and 0 % brings the bare picture back.
