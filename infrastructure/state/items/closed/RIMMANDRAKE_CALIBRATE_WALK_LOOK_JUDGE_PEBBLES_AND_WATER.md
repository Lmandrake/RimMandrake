# RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_PEBBLES_AND_WATER

## Problem
In Ignition's walk look arrival 1 run 11 (`design/concepts/Ignition/version/walk_brief/walk_look_arrival_1.json`, capture folder `/mnt/d/RimTest/data/showings/walk_look_Ignition_20261216_135747_rm_walk_look_ignition_1797458256`, save `IGNITION_0.2.0_WALK_REBUILT_20261216_135925.rws`), three reported defects are judge errors on unmodified vanilla RimWorld rendering, not Ignition defects:

1. **Station 7 Fire sense [3 of 3 passes]** — tile `look/07_Fire_sense/t25_x181_z13.png` (cells `181,13,4,3`):
   - Judge claim: "Three soft, round, light-brown translucent blobs sit around Maria's feet (one just west of her body, two over her shadow below it). They look like stray pasted smudges on the soil next to the fire test colonist."
   - Evidence from save XML (`IGNITION_0.2.0_WALK_REBUILT_20261216_135925.rws`) and vanilla textures:
     - Box `(180..186, 11..16)` contains only `Plant_Grass` at `(182,13..14)`, `Fire` at `(182,13..14)`, `Human` Maria at `(183,13)`, and invisible `RM_IgnitionFixture_DeclaredIgniter` (`drawerType=None`) at `(181,13..14)`. Zero filth, zero flecks, `ashSootDepth = 0.0`, `ashDepth <= 0.0028` (below visible cover threshold).
     - Exact silhouette match (rotated ~180 degrees, scaled near `maxSize=1.0` in `SectionLayer_TerrainScatter`) to vanilla Core `DebrisStoneA` (`/mnt/d/RimTest/data/vanilla17/bundle_textures/ludeon.rimworld.core/textures/Terrain/Scatter/DebrisStoneA.png`, 64x64 soft-edged sprite drawn at `AltitudeLayer.TerrainScatter` on `Soil` with `scatterType=Rocky`). Maria's vanilla sun shadow (`AltitudeLayer.Shadows`) falls across the lower two stones, and a faint grass-fire `airPuff` at `(182, 13.5)` sits nearby.
     - RGB matches other `DebrisStoneA` clusters on the map (e.g. `t09_x9_z110.png` `p95=[136,108,80]` vs `t25_x181_z13.png` `p95=[148,109,74]`).

2. **Station 10 Ash storm [pass 3, plus pass 2 COULD NOT LOOK]** — tile `look/10_Ash_storm/t25_x17_z116.png` (cells `17,116,4,3`):
   - Judge claim: "Right beside the wood log on the open row (top centre-right of the picture), a faint, half see-through beige blob with blurred edges sits on the soil, a ghostly smear unlike the solid pebbles elsewhere, with no smoke or haze to wash it out, right where the owner looks for the two stacks."
   - Evidence from save XML and vanilla textures:
     - Box `(16..23, 115..120)` contains only `Steel` at `(16,119)` and `WoodLog` at `(18,119)`. Zero filth, zero flecks, zero `airPuffs`, zero `ashParcels`, `ashDepth = 0.0`, `ashSootDepth = 0.0`.
     - Exact silhouette match (rotated ~180 degrees, scaled near `maxSize=1.0`) to vanilla Core `DebrisStoneB` (`/mnt/d/RimTest/data/vanilla17/bundle_textures/ludeon.rimworld.core/textures/Terrain/Scatter/DebrisStoneB.png`, 64x64 soft-edged single-stone sprite on `Soil`).
     - Pixel RGB is identical to 1 unit out of 255 to the smaller `DebrisStoneB` in the same station (`t10_x13_z110.png`: `pebble_max=[143,114,83]`, `p95=[135,108,80]` vs `t25_x17_z116.png`: `pebble_max=[143,115,85]`, `p95=[136,109,80]`). Because `walk_look.py` line 283 previously said pebbles look softer only "under smoke or haze", pass 3 explicitly rejected the pebble on clear soil ("with no smoke or haze to wash it out").

3. **Station 4 Red sky [pass 3]** — tile `look/04_Red_sky/t11_x133_z58.png` (cells `133,58,4,3`) compared with `t10_x129_z58.png`, `t02_x129_z55.png`/`t03_x133_z55.png`, and `t22_x145_z61.png`/`t23_x149_z61.png`:
   - Judge claim: "The same patch of soil changes brightness and colour with the camera framing: the three pebbles at the left of t11 (x132 z58) sit on dark grey-brown soil, but in t10, where a pool is in view, the very same pebbles sit on lighter, warmer pinkish soil. The same shift shows between t02/t03 and t22/t23..."
   - Direct pixel RGB measurement across the 100-pixel overlapping strip of each adjacent tile pair proves the pixels are identical (simultaneous colour contrast illusion next to cool grey-teal shallow water):
     - `t10_x129_z58.png` vs `t11_x133_z58.png`: mean RGB `[74.800, 62.297, 59.549]` vs `[74.800, 62.297, 59.550]`, mean absolute pixel difference `0.084 / 255`.
     - `t02_x129_z55.png` vs `t03_x133_z55.png`: mean RGB `[70.967, 59.145, 56.850]` vs `[70.965, 59.149, 56.851]`, mean absolute pixel difference `0.077 / 255`.
     - `t22_x145_z61.png` vs `t23_x149_z61.png`: mean RGB `[77.553, 64.567, 61.420]` vs `[77.557, 64.564, 61.421]`, mean absolute pixel difference `0.622 / 255`.

## Proposed fix
Extend `BRIEF` in `src/RimMandrake/rimflow/walk_look.py` (and `design/specs/2026-12-13-walk-needs-a-judged-look/boundary.md` + `src/RimMandrake/rimflow/selftest_walk_look.py`) to note two ordinary RimWorld rendering facts:
1. Vanilla `TerrainScatter` pebbles (`DebrisStoneA` cluster of three and `DebrisStoneB` single stone) scale randomly up to one cell wide and have soft, slightly blurred semi-transparent edges at close zoom even on bare soil in clear air or under a pawn's shadow (not only under smoke or haze): they are ordinary RimWorld art, never stray smudges or ghost marks.
2. Cool teal shallow water next to brown soil creates an optical simultaneous-contrast illusion that makes adjacent soil appear warmer or lighter in a tile that includes water than in an adjacent soil-only tile; do not report a framing-dependent colour shift between overlapping tiles unless a visible seam or jump appears inside one tile or across the overview.

## Acceptance test
`python3 src/RimMandrake/rimflow/selftest_walk_look.py` passes with regression cases checking that `walk_look.py`'s `BRIEF` covers large soft-edged vanilla scatter pebbles in clear air / under pawn shadows and simultaneous colour contrast next to water.
