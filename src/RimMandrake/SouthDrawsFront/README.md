# RimMandrake South Draws Front

Where two things overlap, the more southern one is drawn in front. The rule and its measurements are in
`Source/SouthDrawsFrontKernel.cs`. The tests are `selftest_south_draws_front.py` and
`selftest_south_draws_front_scenarios.py`.

## Heights that are free for another mod's own picture

A height is the y of a mesh. BuildingOnTop is y 6.2195. The Item layer is y 6.5854.

| height above BuildingOnTop | what is there |
|---|---|
| 0 to 0.30 | this mod: every plant and building, by its row. Never put a mesh here |
| 0.30 to 0.337 | vanilla's small parts of a building (its body + 0.0366), in the 12 rows at the south edge of the map only |
| 0.32 to 0.36 | free: over all plants and buildings, under items and pawns. Greentide's canopy, bark and steam are here |

A mesh below BuildingOnTop is hidden by every plant and building over it. Keep two meshes of your own at least 0.001 apart. Two
flat pictures at one height, or closer than 0.000009, show horizontal stripes where they overlap.

## Large plants beside unexplored rock (RimWorld 1.7)

A plant larger than one cell on explored ground shows its whole picture over the fog of war. A plant in the fog shows nothing.
`Source/CrownsOverFog.cs` does it with two meshes per map section, made again only when the plants, the fog or the light near
them change:

- The fog mask paints nothing. It lies 0.02 under the fog's height and its shader lifts it to 0.04 over the fog, in the fog's own
  render queue (3175). So the plant on the screen is the printed one, with every dark layer that another mod laid over it.
- The light correction gives the part of a plant over a mountain the light of the open ground at the mountain's edge, in render
  queue 3101. A lamp's light fades from the edge on. The light belongs to the place, not to the plant: two crowns over one place
  have the same light. A plant under a mountain's roof, and a crown over a built roof, keep the shade.

What your mod draws over a plant, on a cell that is in the fog, shows inside the outline of that plant. Do not draw a solid picture
over fogged cells. A dark layer in a render queue up to 3175 and under the fog's height is right.

Pictures and cost in a game: `stage_fog_live.py` (staged scenes) and `save_fog_live.py` (a saved map; `--at NAME:X,Z` adds a
place). `CrownsOverFog.LightAt` gives the light as it is and as it is corrected, at each corner of a rectangle of cells.

## The order inside one row

Two plants in one row have no "south". Each one gets a fixed height from its column, so the order stays the same after a reload
and across the borders of map sections. The columns repeat after 24 cells on maps of 200 to 300 cells, 23 on 325 and 12 on 1000.
On a map of 1000 cells, two plants wider than 12 cells in one row can still show stripes.

Two pawns in one row get heights from their columns too. The columns repeat after 8 cells, and after 3 on a map of 1000. An animal's
picture lies flat, because two tilted pictures of different sizes cross. Where southern plants are drawn again over two animals of
one row, each place is drawn once.
