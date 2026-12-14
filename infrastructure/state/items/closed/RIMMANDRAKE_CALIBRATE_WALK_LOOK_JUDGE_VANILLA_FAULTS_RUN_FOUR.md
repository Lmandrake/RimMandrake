## Context
Ignition 0.2.0 `walk_look_arrival_1.json` (build `29961ee8e18e9de9ecd2afcf1219e8cc95d3b48b`, sha `fa92d29dc06f632404ec452f016bb9db54a116f5`, captures `/mnt/d/RimTest/data/showings/walk_look_Ignition_20261214_061155_rm_walk_look_ignition_1797257507`, savegame `IGNITION_0.2.0_WALK_REBUILT_20261214_061839.rws`) named 15 defects. Nine real mod/art/walk-staging defects (plus the Station 6 granite-room LOOK-line mismatch) were fixed in Ignition in `RIMMANDRAKE_FIX_IGNITION_WALK_LOOK_FAULTS_BEFORE_RUN_FOUR`. The remaining **6 judge defect lines (5 distinct vanilla looks)** are verified judge errors on unmodified vanilla RimWorld rendering; nothing was changed in Ignition's mod code for them.

Acceptance test: none, calibrating the `walk_look` judge brief/rubric is outside this steward run's authority (steward rules forbid changing the judge's brief, rubric, or calibration).

## Judge errors documented (unchanged in Ignition mod code)

### 1. Station 2 Plumes: unmodified vanilla 6:00 AM `SectionLayer_SunShadows` cast by the two granite rooms (`t75_x21_z22.png`, `t65_x21_z19.png`, `t85_x21_z25.png`, `t84_x17_z25.png`, `t95_x21_z28.png`)
- Judge claim (`[3/3]` overrun): "weather haze cut off at hard straight edges: The weather-bank haze in the lower-left of the tile stops at hard straight lines (a vertical edge at about x=345, a horizontal edge near y=730 and a straight slant), so it is cut off sharply instead of thinning out at its edges."
- What the tiles and map geometry prove: Station 2 Plumes contains two 7 x 7 granite rooms at world `x = 29..35, z = 17..23` (south shut room) and `x = 29..35, z = 25..31` (north open room, open doorway at `(29, 28)`, 1-cell alley between rooms at `z = 24`). At 6:00 AM dawn, unmodified vanilla `SectionLayer_SunShadows` projects every wall's shadow west-southwest by `(-7.22, -2.78)` cells:
  - West wall of both rooms (`x = 29.0`) -> `29.0 - 7.22 = 21.78`, matching the exact measured vertical edge at `px = 171` (`world_x = 21.78`, `~345` in 2x coordinates) in `t45`, `t55`, `t65`, `t75`, `t85`, `t95`, `t84` and `Plumes.png` (`px = 326.5`).
  - South wall of south room (`z = 17.0`) -> `17.0 - 2.78 = 14.22`, matching `t45` (`py = 267`).
  - South wall of north room (`z = 25.0`, sun shining through the `z = 24` alley) -> `25.0 - 2.78 = 22.22`, matching `t65` (`py = 76`) and `t75` (`py = 363`).
  - North jamb of open doorway (`z = 29.0`, sun shining through the `(29, 28)` doorway) -> `29.0 - 2.78 = 26.22`, matching `t85` (`py = 267`).
  - Diagonal slant in `t65` / `t75`: measured `dx/dz = 2.49`, matching the 6:00 AM sun-ray slope `7.22 / 2.78 = 2.60` past the north room's SW corner `(29.0, 25.0)`.
- Nothing in Ignition draws any geometry at `x = 21.78`, `z = 22.22`, or `z = 26.22`. This is the same dawn `SectionLayer_SunShadows` phenomenon as Station 6 Blast's shed shadow calibrated in `RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_VANILLA_FAULTS_RUN_THREE` #3-#4, here falling across the Plumes weather banks.

### 2 & 3. Station 3 Ash: unmodified vanilla `SectionLayer_Sand` rendering of 3 x 3 `map.sandGrid` patches (`t03_x77_z1.png`, `t09_x77_z4.png`, `t37_x69_z19.png`, `t43_x69_z22.png`)
- Judge claims (`[3/3]` art x2): "south sandy cache patch shows hard cell-line seams and a pasted square" (`t03`, `t09`) and "north sandy cache patch shows hard straight seams and a lighter pasted rectangle" (`t37`, `t43`).
- What the tiles and savegame `IGNITION_0.2.0_WALK_REBUILT_20261214_061839.rws` (`map 1`) prove:
  - Ignition `ashDepth = 0.0` on every cell in `(76..82, 1..6)` and `(68..75, 18..26)`.
  - `terrainGrid` is uniform vanilla `Soil` (`34465`) on every cell of both patches.
  - Both `RM_IgnitionFixture_SandCacheWhole` and `RM_Dunes_BuriedCache` have `drawerType = None` (draw nothing).
  - `MovingDunes` `SectionLayer_DuneSand` is inactive (`DuneFieldRegistry.IsActive(map) == false` on the non-dune TemperateForest stage map), so `Patch_SectionLayerSand_Regenerate` falls straight through to unmodified vanilla `SectionLayer_Sand`.
  - `map.sandGrid.depthGrid` contains only two uniform 3 x 3 blocks of `65535` (depth `1.0`) at `(78..80, 2..4)` and `(70..72, 22..24)`.
  - The cell-line brightness steps at `(x=79.0, z=4.0)` and `(x=71.0, z=24.0)` are unmodified vanilla RimWorld 1.7 `SectionLayer_Sand` rendering of a 3 x 3 sand block on `Soil`.

### 4. Station 1 Whole fire: unmodified vanilla `GameFont.Tiny` glyph spacing for lowercase `l` in `Adèle` (`t32_x121_z10.png`)
- Judge claim (`[2/3]` art): "fire-start caption has stray gap in pawn name: The fire-start caption under the origin cell reads 'Lit by order (Adèl e)', with a stray gap inside the name, unlike the clean 'Adèle' pawn label."
- What the tiles and savegame XML prove:
  - Savegame `map 1` confirms `RM_FireStartMark` at `(121, 0, 12)` stores the exact string `actor = 'Adèle'` with no space.
  - `Thing_RM_FireStartMark.DrawCauseLabel()` calls vanilla `GenMapUI.DrawThingLabel(this, LabelText, ...)`.
  - Direct pixel comparison of `t32_x121_z10.png` (`Lit by order (Adèle)`) against the unmodified vanilla pawn nameplate `Adèle` in `t30_x113_z10.png` (`(114, 12)`) shows the exact same 4-pixel advance gap between lowercase `l` and `e` in both: unmodified vanilla RimWorld `GameFont.Tiny` glyph spacing.

### 5. Station 1 Whole fire: unmodified vanilla `Soil` `FadeRough` bleed over `TileGranite` (`t84_x129_z25.png`)
- Judge claim (`[2/3]` mismatch): "granite firebreak tiles narrow, blurred, decal-like: ... the pattern stops about a quarter cell inside the strip's two cells on the west, east and north sides, so the break looks narrower than two cells and like a fuzzy pasted decal rather than a solid tiled floor."
- What Core RimWorld XML and savegame `map 1` prove:
  - `wk_whole_fire.py` lays unmodified vanilla `TileGranite` (`Terrain_Floors_StoneTile.xml`: `TileStoneBase`, `renderPrecedence = 220`, `color = (105, 95, 97)`) on `(132..133, 5..24)` inside unmodified vanilla `Soil` (`Terrain_Natural.xml`: `renderPrecedence = 340`, `edgeType = FadeRough`).
  - Because `Soil` has `renderPrecedence = 340 > 220` and `edgeType = FadeRough`, vanilla RimWorld's `SectionLayer_Terrain` bleeds `Soil` ~0.25 cells inward over the edges of any adjacent built floor (`TileGranite`, `PavedTile`, `Concrete`, `WoodPlankFloor`). Ignition contains zero terrain rendering code.

### 6. Station 1 Whole fire: unmodified vanilla `ThingDefOf.Steel` `stackCount = 1` sprite (`t58_x145_z16.png`)
- Judge claim (`[1/3]` mismatch): "steel stack drawn as rust-orange rock lump: The 'loose steel stack' at (148,18), upper right of the picture, is drawn as a rust-orange, mottled rock-like lump with a '1' label, not grey steel".
- What the savegame and `scene_names.py` prove:
  - Savegame `map 1` confirms `(148, 18)` holds unmodified vanilla `ThingDefOf.Steel` with `stackCount = 1` (the `BUILD` verb in `scene_names.py` spawns items at `stackCount = 1`).
  - In vanilla RimWorld, `Steel` at `stackCount = 1` draws `Things/Item/Resource/Steel/Steel_a.png` (a single rust-mottled metallic ore chunk), already noted as an uncalibrated vanilla sprite in `RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_VANILLA_ART_FAULTS` / `RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_VANILLA_FAULTS_RUN_TWO`.

## Requested calibration
Add concise lines to the `walk_look` judge brief (`src/RimMandrake/rimflow/walk_look.py`) noting that:
1. Unmodified vanilla dawn `SectionLayer_SunShadows` cast westward from nearby walls/rooms (including bright sunbeams through alleys and open doorways) are never a smoke/haze overrun defect.
2. Unmodified vanilla `SectionLayer_Sand` rendering of small `map.sandGrid` blocks (including internal cell-line brightness steps) is never a mod art defect.
3. Unmodified vanilla `GameFont.Tiny` letter spacing (such as lowercase `l` followed by `e` in `Adèle`) is never a caption defect.
4. Unmodified vanilla `Soil` (`FadeRough`, `renderPrecedence = 340`) ~0.25-cell overlap over lower-precedence built floors (`TileGranite`, etc.) and vanilla `Steel` `stackCount = 1` (`Steel_a.png` rust-mottled ore lump) are never mod art/mismatch defects.
