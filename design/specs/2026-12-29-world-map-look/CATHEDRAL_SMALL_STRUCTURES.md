# The Rust Cathedral from orbit as rusty land with many small structures

**State:** built (`BiomesShell`, `<ruins>` of `looks.xml`; what it promises: `boundary.md`). The user accepted the pictures on Dec 31 2026: "Ok. Now I have seen. I accept." One thing differs from those pictures by the user's order of the same day ("The place must look like it is thoroughly looted already"): the great mount is dull, stripped, rust-stained old bronze and not gold, and no glint lies on the land. The accepted pictures are on `D:\ClaudeWork\rimmandrake\art\rust-cathedral-from-orbit-2026-12-31\look.html`, the pictures of the game in `built\` beside that page.

**The user's order (Dec 31 2026):** "please go and find a happy medium. I understand you didn't like the old rusty brown patch... so add structure to it to pull out structures LIKE this through that rusty brown, at the appropriate scales of drawing, don't make the whole thing into one huge structure please."

## The drawings (`assets/city_small/`)

- `whole.webp` and `ruined.webp`: the same 16 structures, 4 by 4. Row by row from the top left: stepped mount, spiral mount, gun battery, stepwell; sump baths, muster court, port pads, roundhouse; black halls, ribbed halls of the metal works, cell racks, reservoir; breaker cradles, chimneys, maze, stalls.
- `hub.webp`: the one great mount in its ring of black halls, for the hub tile only, as the user saw it: of gold. It does not ship; `method/ruins.py` takes its outline.
- `mount_looted.webp`: the same mount after the looting. This one ships.
- `avenue.webp`: one piece of avenue.

## The layout

- Each tile of the biome shows what the map builder deals to that tile: its great piece, its one or two quarters (a quarter is a kind of city district, such as port, housing or metal works), and the maze when the tile has the maze. So a landing agrees with the picture.
- The largest structure of a tile is 0.42 to 1.04 tiles wide. The others are about half of that, and a few crumbs of wall are 0.24 to 0.38. Size follows broad patches of the land, so no grid of tiles shows.
- Far from the hub a tile with a small main structure shows nothing else. Without that rule the far view turns the outer ruins into even gravel.
- Whole or ruined: the tiles of the belt next to the hub (belt `court`) are all whole, inner tiles 1 in 10 ruined, outer tiles more ruined with distance, border tiles 95 in 100 ruined. The map builder also deals each tile a sector state: `dead` (the machines there stopped) adds ruin, `live` (the machines there still run) removes ruin, and `plain` changes nothing.
- The ground is the plain rust ground, darker near the hub and more orange at the border.
- The wheel is only a hint: short broken avenue pieces that point to the hub along 14 rays.

## How the game draws the layout

- `RM_CityRuins.Lay` lays one flat picture for each structure, 713 for the 236 tiles of the planet of Dec 31 2026, once for each redraw of the globe.
- The tile's deal comes from `RM_CityWorld.Dealt` of the mod of the Rust Cathedral (world seed and tile number), asked by name. Without that class `RM_CityDeal.Draw` deals by the same rules.
  The globe never reads the mutators of a tile: a tile carries none until a map is made.

## What was checked

- Each of the 713 pictures has the place, size, turn, drawing and tone of the accepted still (`accepted_layout.json`, `selftest_world_map_looks.py`).
- In the game (Steve3, Dec 31 2026) a separate judge compared the far view and the near view with the accepted stills: MATCH in both, 7 points of 7.
- Not seen in the game: the deal spoken by the mod of the Rust Cathedral itself, which was not on the list of that game. A test runs that case with a stand-in of the class.
