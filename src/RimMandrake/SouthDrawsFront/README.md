# RimMandrake South Draws Front

Where two things overlap, the one whose foot (the south edge of its cells) lies farther south is drawn in front. The rule holds
for every thing that stands on the ground: people, animals, corpses, plants, buildings, doors, items, chunks, fire, with all the parts
that their comps and render nodes draw. The rule and its measurements are in `Source/SouthDrawsFrontKernel.cs`. `Source/Band.cs`
decides which row a thing has.

- Tests: `selftest_south_draws_front_scenarios.py` (every kind against every kind, on the real C#), `selftest_south_draws_front.py`,
  `selftest_draw_order_census.py`.
- `draw_order_census.py` lists every def that the rule does not reach. A new kind of ours fails it until it is ordered or is on the
  list of named exceptions with its reason.
- In a game: `stage_draw_order_live.py --game <name> --out <folder>` puts each pair of kinds on a map, both ways round.
  `prove_draw_order_live.py` judges any map that is open.

## How it works

The heights from 4.816 to 6.520 are one band. The band has one row for each row of map cells, the south row on top. A thing keeps
the height that vanilla or its mod gives it until the moment it is drawn or printed. Then that height is pressed into the row of
the thing. So a def, a comp or a render node needs no change to be in the order, and vanilla's order stays inside one row: door,
wall, machine, plant, item, who lies, who stands, fire.

- A thing on a table, a bed or a shelf has the row of that furniture.
- A deck that people walk over (more than one row deep, passable) has the row of its north edge.
- A lamp or a sign on a wall has the row of the wall, or its own if that is farther south.
- A fire on a pawn, and what a pawn holds, have the row of the pawn.
- A walking pawn goes from row to row halfway between them. About halfway it can be before or behind the things of the southern row.

## What is not in the order

| what | why |
|---|---|
| floors, filth on floors, conduits, floor pads, plants of one cell or less below LowPlant | flat ground: everything stands on it |
| motes, gas, projectiles, falling and thrown things, flying pawns | in the air. Southern flying pawns are before northern ones |
| blueprints, overlays, name labels, selection marks, lines to a target | signs for the player, not objects |
| weather, light, roofs, fog of war | they lie over the whole map |
| parts that a building draws at the Pawn layer or higher (a bridge's cable, a door's lintel) | their author wants them over people |
| canopies, hatches in the ground and hulls, by name | `LEFT_OUT_BY_NAME` in `draw_order_census.py` has each one with its reason |
| a picture wider than 3 cells that no thing owns | a dark or a mist of a map component: it lies over places, not over things |
| two see-through pictures that overlap, one printed and one drawn in real time | the engine paints whole meshes one after another; see-through pictures do not write depth |

Under a wide dark of another mod (Greentide's canopy, the murk of the Abyss) a pawn must stay over that dark, or the player does
not see it. There pawns and corpses lie in a second band (7.30 to 8.72), and the parts of the printed pictures south of each one are
drawn once more over it (`Source/OverPlaces.cs`, `Source/SouthernPlantsOverAnimals.cs`). These southern things are not drawn again
there, so a pawn is before them: a plant of one cell or less, a see-through picture, and the moving parts of a building. The reason:
the first does not reach over the pawn's cell, and the engine cannot sort the other two after the dark.

A great root or a fallen log of another mod is one solid picture over the plants. A pawn on it is not covered by the plants south of
it, for the picture covers them too, and an item on it lies over it, as in vanilla. The other mod says where its picture is solid by a
Harmony postfix on `SouthernPlantsOverAnimals.Stands` that sets the result to false (parameters by name: `map`, `body`, `half`). An
item under a dark of a whole land lies in the dark, in its row.

## Heights that are free for another mod's own picture

A height is the y of a mesh. BuildingOnTop is y 6.2195. The Item layer is y 6.5854.

| height | what is there |
|---|---|
| 4.816 to 6.520 | this mod: every standing thing, by its row. A small mesh of yours here goes to the row that it lies in |
| 6.540 to 6.580 (0.32 to 0.36 over BuildingOnTop) | free for a map layer, or for a picture wider than 3 cells: over all standing things. Greentide's canopy, bark and steam are here. A smaller picture that is drawn in real time goes to its row |
| 7.30 to 8.72 | this mod: pawns and corpses under a wide dark, items under a small picture |

A map layer that asks `SouthDrawsFrontKernel.BuildingAltitude(layer, row, map depth)` for its heights keeps them (Gimme Some Slack).
A map layer at vanilla's fixed heights is moved: each quad goes to the row of the building under it. Keep two meshes of your own at
least 0.001 apart. Two flat pictures at one height, or closer than 0.000009, show horizontal stripes where they overlap.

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

Two things of one kind in one row have no "south". Each one gets a fixed place from its column, so the order stays the same after a
reload and across the borders of map sections. The columns of large plants repeat after 24 cells, and after 12 on a map of 1000
cells. There, two plants wider than 12 cells in one row can still show stripes. The columns of pawns repeat after 3 cells, of pawns
that lie after 2, of buildings after 4. Animals wider than 2 cells have four times as many columns (12 standing, 8 lying), each with
room for what is behind the body, the body, and two heights of what lies on it; they draw behind a smaller pawn of their column. Two of them 12 cells apart can still show
stripes where they overlap (only beasts wider than 12 cells do). Fliers of one row have 24 places by their own number. All pictures of a pawn lie flat, because two tilted pictures of different sizes cross.
