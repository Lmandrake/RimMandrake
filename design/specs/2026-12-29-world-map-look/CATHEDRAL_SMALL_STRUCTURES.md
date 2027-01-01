# The Rust Cathedral from orbit as rusty land with many small structures: a proposal, not built

**State:** a proposal for the user's judgement. No mod holds it. The page with the pictures is `D:\ClaudeWork\rimmandrake\art\rust-cathedral-from-orbit-2026-12-31\look.html`, and the scripts that drew the pictures are in `work\` beside that page.

**The user's order (Dec 31 2026):** "please go and find a happy medium. I understand you didn't like the old rusty brown patch... so add structure to it to pull out structures LIKE this through that rusty brown, at the appropriate scales of drawing, don't make the whole thing into one huge structure please."

## The drawings (`assets/city_small/`)

- `whole.webp` and `ruined.webp`: the same 16 structures, 4 by 4. Row by row from the top left: stepped mount, spiral mount, gun battery, stepwell; sump baths, muster court, port pads, roundhouse; black halls, ribbed halls of the metal works, cell racks, reservoir; breaker cradles, chimneys, maze, stalls.
- `hub.webp`: the one great gold mount in its ring of black halls, for the hub tile only.

## The layout

- Each tile of the biome shows what the map builder deals to that tile: its great piece, its one or two quarters (a quarter is a kind of city district, such as port, housing or metal works), and the maze when the tile has the maze. So a landing agrees with the picture.
- The largest structure of a tile is 0.42 to 1.04 tiles wide. The others are about half of that, and a few crumbs of wall are 0.24 to 0.38. Size follows broad patches of the land, so no grid of tiles shows.
- Far from the hub a tile with a small main structure shows nothing else. Without that rule the far view turns the outer ruins into even gravel.
- Whole or ruined: the tiles of the belt next to the hub (belt `court`) are all whole, inner tiles 1 in 10 ruined, outer tiles more ruined with distance, border tiles 95 in 100 ruined. The map builder also deals each tile a sector state: `dead` (the machines there stopped) adds ruin, `live` (the machines there still run) removes ruin, and `plain` changes nothing.
- The ground is the plain rust ground, darker near the hub and more orange at the border.
- The wheel is only a hint: short broken avenue pieces that point to the hub along 14 rays.

## How the game would draw the layout

- `BiomesShell` already lays flat pictures on the globe from a sheet of 4 by 4 (`RM_WorldLooks.BuildForms`). The structures use the same way: one flat picture for each structure, about 700 for the 236 tiles of the present planet, built once for each redraw of the globe.
- The tile's deal comes from `RM_CityWorld.Dealt` (world seed and tile number). The planet of Dec 31 2026 carries no dealt mutators until a map is made, so the globe must ask the deal and must not read the mutators. On Dec 31 2026 `RM_CityWorld` is only in the HanSolo run folder `~/hansolo/runs/RustCathedral-20261222T175928Z` (mod version 0.3.6) and not on main, so that mod lands first.
- Picture memory `[calculated from the sizes of the present files]`: two sheets of 2048 in DXT5 with mips 10.7 MB, the hub at 1024 1.3 MB. `City.dds` and `CityMount.dds` (8.0 MB) go. The net is about 4 MB more.
- Without the Rust Cathedral mod: the biome `RM_RustCathedral` is in that mod, so the planet has no such tile and nothing is drawn. `BiomesShell` must reach the deal by name, so that `BiomesShell` loads without the mod.

## What was checked

- The offline globe is drawn with the look's own shaders. Against the live picture of the same camera, the mean difference was 12 of 255 before the colour fit.
- A separate judge passed the far view and the near view on all 8 points, and passed the match of four tiles with their maps.
- Not seen: the layout in the game.
