# RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_VANILLA_ART_FAULTS

Caused by: `RIMMANDRAKE_FIX_IGNITION_WALK_LOOK_FAULTS_BEFORE_HIS_WALK`
Source record: `design/concepts/Ignition/version/walk_brief/walk_look_arrival_1.json`
Capture folder (on `stevedesktop-wsl`): `/mnt/d/RimTest/data/showings/walk_look_Ignition_20261213_233129_rm_walk_look_ignition_1797233475`
Save XML verified (on `stevedesktop-wsl`): `/mnt/d/ClaudeWork/rimmandrake/instances/c/Saves/IGNITION_0.2.0_WALK_REBUILT_20261213_234126.rws`

Acceptance test: none, judge brief/rubric calibration against unmodified vanilla RimWorld art, sun shadows, terrain seams, hair, and door paint (a steward run may not edit the judge brief, rubric, or calibration; change nothing in Ignition for these items).

## Judge errors documented (unchanged in Ignition)

### Station 1 Whole fire
1. **Vanilla granite door in granite wall** (`look/01_Whole_fire/t10_x137_z19.png`, cells `137,19,4,3`):
   - Judge claim: "The door at the top of the upper refuge's west wall is a narrow pair of plain dark boxes with dashes, clearly thinner than the wall below it, with the wall's black end cap showing at the join, so it looks stuck on rather than set into the wall."
   - What the tile shows: Unmodified vanilla RimWorld `Door` (`stuff=BlocksGranite`) between unmodified vanilla `Wall` (`stuff=BlocksGranite`) cells (`Buildings_Structure.xml`). Ignition does not alter door or wall graphics or thickness.
2. **Vanilla single-item `Steel` stack art** (`look/01_Whole_fire/t06_x137_z10.png`, cells `145,16,4,3`; `look/01_Whole_fire/t10_x137_z19.png`, cells `145,19,4,3`; and Station 10 `look/10_Ash_storm/t04_x13_z116.png`, cells `17,116,4,3`):
   - Judge claim: "brown rock-like lump / orange-brown lump with rusty spots / rust-brown rocky lump with orange streaks that does not look like steel."
   - What the tiles show: Unmodified vanilla RimWorld `Steel` at stackCount 1 (`Steel_a.png`), which renders as a small brown-rust metallic lump in base RimWorld.
3. **Contradictory "no grass at all" claim** (`Whole_fire.png`, cells `113,1,40,30`):
   - Judge claim (part 3): "the whole field is bare sand with no grass at all, so there is no grass for the front to burn across."
   - What the tile and log show: Parts 1 and 2 of the same judge run explicitly saw the grass bank and burning grass front; green grass tufts are visible in `Whole_fire.png`, `t05_x125_z10.png`, and `t06_x137_z10.png`, and `rebuild_scene.py.log` records `sc_whole_fire:staged_front_at_break PASS`.

### Station 2 Plumes
4. **Vanilla RimWorld early-morning sun shadows (`SectionLayer_SunShadows`)** (`look/02_Plumes/t05_x13_z10.png`, cells `21,16,4,3` and `21,13,4,3`; `look/02_Plumes/t09_x13_z19.png`, cells `21,19,4,3`; `look/02_Plumes/t13_x13_z28.png`, cells `21,28,4,3` and `17,28,4,3`):
   - Judge claim: "hard-edged rectangular blocks / straight vertical seam / straight horizontal line" in the smoke overlay.
   - What the tiles show: Pixel measurement locates sharp brightness steps at `x = 21.792`, `z = 14.219`, and `z = 22.219` — exact offset `(-7.208, -2.781)` from the two roofed 7x7 granite rooms at `(29..35, 17..23)` and `(29..35, 25..31)` (8.000-cell spacing matching room spacing `25 - 17 = 8`). These are vanilla RimWorld roof/wall sun shadows already ruled out in Ignition ledger checkpoint `HOLDER.run-1797016048`.
5. **Vanilla RimWorld soil texture wrap seam (128-cell period)** (`look/02_Plumes/t01_x13_z1.png`, cells `13,4,4,3`; and Station 4 `look/04_Red_sky/t04_x133_z64.png`, cells `141,70,4,3`):
   - Judge claim: "A straight vertical seam runs top to bottom ... where the ground's brightness and haze change abruptly / soil texture suddenly changes tone and pattern."
   - What the tiles show: Pixel measurement places the vertical texture step at `x = 15.615` in Station 2 and `x = 143.615` in Station 4 — an exact `128.000`-cell period on bare soil with zero Ignition overlays drawn there.

### Station 3 Ash
6. **Vanilla `map.sandGrid` (`SectionLayer_Sand`) cell hairlines around sand caches** (`look/03_Ash/t01_x77_z1.png`, cells `77,1,4,3`; `look/03_Ash/t04_x65_z19.png`, cells `69,19,4,3` and `69,22,4,3`):
   - Judge claim: "straight hairlines cut the soft lit patch / pale glow ... faint straight seams along cell lines."
   - What the tiles show: Vanilla RimWorld `SectionLayer_Sand` sub-cell mesh boundaries of the 3x3 sand caches at `(78, 2)` and `(70, 22)`.
7. **Vanilla `Plant_Bush` and terrain scatter pebble** (`look/03_Ash/t02_x65_z10.png`, cells `69,13,4,3` and `73,10,4,3`):
   - Judge claim: "olive-green pile at x71 z15 is a fuzzy blob with no outline and no stack label" and "at x76 z12, there is a faint half-see-through rock-shaped smudge ... a ghost next to the real outlined chunk."
   - What the tile and save XML show: `(71, 15)` is a vanilla `Plant_Bush` (`Plants_Wild_General.xml`, unlabelled because plants have no stack label); `(76, 12)` is a vanilla terrain scatter pebble in roof shadow.

### Station 4 Red sky
8. **Vanilla 1x1 granite `Wall` anchor and outside-rect `SteamGeyser`** (`look/04_Red_sky/t03_x121_z64.png`, cells `121,70,4,3`; `look/04_Red_sky/t06_x121_z73.png`, cells `121,73,4,2`; `look/04_Red_sky/t00_x121_z55.png`, cells `121,58,4,3`):
   - Judge claim: "black-outlined square with brick-patterned sides around a dark centre, a box-like icon pasted onto the soil" and "black hole with a light rim sits in a blotch of orange sand, a stray blob."
   - What the tiles and save XML show: `(122, 73)` is an unmodified vanilla 1x1 `Wall` (`BlocksGranite`); `(119, 60)` is a vanilla `SteamGeyser` outside the station rectangle (`x >= 121`) visible in the 1-cell tile border.
9. **Vanilla `WaterShallow` tile seam** (`look/04_Red_sky/t01_x133_z55.png`, cells `141,61,4,3`):
   - Judge claim: "The right pool's water shows faint straight seams along cell lines (a horizontal line across the middle and a vertical one near the centre)."
   - What the tile and code show: The identical seam at `z = 62.01` appears on both pools; `HeatAshSky.UpdateSky` draws zero water quads at tick 600 (`bucket = (int)(0.058 * 16) = 0`), confirming this is vanilla `WaterShallow` mesh rendering.

### Station 5 Incoming fire
10. **Empty NE corner with vanilla terrain scatter pebble** (`look/05_Incoming_fire/t11_x89_z82.png`, cells `89,82,4,3` and `89,85,4,2`):
    - Judge claim: "The upper area where the dry-grass patch should be is plain soil, with only a stray pale smooth blob" / "A pale, blurry round blob sits on the soil."
    - What the tile and staging show: The upper patch (`C`) is in the NW quadrant (`x 71..79, z 75..83`), not the NE corner (`x 89..92, z 82..87`). The round mark is a vanilla terrain scatter pebble.

### Station 6 Blast
11. **Vanilla `Artist` hair on Carys (no hat worn)** (`look/06_Blast/t04_x13_z66.png`, cells `13,69,4,3` and `13,72,4,3`):
    - Judge claim: "Carys has a thin black oval outline around her head, as wide as a hat brim, with nothing filled in ... like a hat with its texture missing or a stray ring."
    - What the tile and save XML show: Save XML confirms Carys wears only `Apparel_BasicShirt` and `Apparel_Pants` (no headgear) and has vanilla `<hairDef>Artist</hairDef>` with `hairColor = (0.339, 0.306, 0.284)` (identical style and palette to unsooted Tasha in `03_Ash/t05_x77_z19.png`). The dark-outlined swept bangs and bun blended visually with the charred soil behind her head.
12. **Charred granite door paint and vanilla per-cell `Building.ChangePaint`** (`look/06_Blast/t03_x1_z66.png`, cells `9,66,4,3` and `9,69,4,3`; `look/06_Blast/t01_x13_z57.png`, cells `13,63,4,3`):
    - Judge claim: "per-cell squares that get darker in steps, with hard vertical seams at each cell edge" and "the door between them has no char at all."
    - What the tiles and save XML show: Save XML confirms the door at `(10, 0, 70)` has `paintColorDef = RM_IgnitionSoot_Charred` and pixel sampling measures door RGB `[41.6, 27.7, 16.2]` — darker than the charred granite wall bricks beside it (`[47.5, 30.9, 18.3]`). Cell-stepped darkening on buildings is inherent to RimWorld's vanilla `Building.ChangePaint` API required by locked bar `blast_show_soot_on_things`.
13. **Muffalo soot dusting matches locked test contracts** (`look/06_Blast/t04_x13_z66.png`, cells `13,66,4,3`):
    - Judge claim: "The muffalo is almost solid black-brown all over, a heavy coating rather than the dusting with darker streaks."
    - What the tile and contracts show: Close inspection (`muffalo_zoom.png`) shows grey-olive wool dusting with darker black streaks and visible eyes; `SmudgeDust = 0.75` is explicitly pinned by `SootTests.cs` (`meanDark >= 0.75`, `floorDark >= 0.6`) and `live_pawn_soot_darkening.py` (`<= 0.50`).
