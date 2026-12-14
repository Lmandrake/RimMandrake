# Calibrate walk_look judge against unmodified vanilla RimWorld art, shadows, sandGrid, terrain seams, and charred door paint (Ignition run 2)

Source record: `design/concepts/Ignition/version/walk_brief/walk_look_arrival_1.json` (build `aca83fd0055e6de4681894fa7cf6b16377e64363`, capture folder `/mnt/d/RimTest/data/showings/walk_look_Ignition_20261214_020529_rm_walk_look_ignition_1797242708`, save `/mnt/d/ClaudeWork/rimmandrake/instances/c/Saves/IGNITION_0.2.0_WALK_REBUILT_20261214_020744.rws`).

Acceptance test: none, calibration of the walk_look judge brief against unmodified vanilla RimWorld art, sun shadows, sandGrid, soil UV seams, and painted doors (steward rules forbid changing the judge brief or rubric during a mod steward run).

## Judge errors documented (unchanged in Ignition)

### Station 1 Whole fire
1. **Vanilla single-item `Steel` stack art** (`look/01_Whole_fire/t58_x145_z16.png`, cells `145,16,4,3`; also Station 3 `look/03_Ash/t20_x73_z10.png`, cells `73,10,4,3`; Station 10 `look/10_Ash_storm/t24_x13_z116.png`, cells `13,116,4,3` and `look/10_Ash_storm/t23_x9_z116.png`, cells `9,116,4,3`):
   - Judge claim: "single rust-orange lump that looks like a stone chunk, not a stack of steel" / "reddish-brown lump like rust or rock, not grey steel" / "rust-brown, orange-tinted lump ... not grey metal".
   - What the tiles and save XML show: Unmodified vanilla RimWorld `Steel` (`stackCount = 1`), rendered by base-game `Steel_a.png` (a small reddish-rust metallic lump). Already filed in `RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_VANILLA_ART_FAULTS` (#2). Ignition does not modify `Steel` textures.
2. **Vanilla small `Fire` sprites** (`look/01_Whole_fire/t32_x121_z10.png`, cells `121,10,4,3`; also Station 6 `look/06_Blast/t39_x13_z69.png`, cells `13,69,4,3`):
   - Judge claim (St1): "small fires around the ignition ring ... are flat, outlined flame icons" and (St6): "The lit hay at right has a small round orange disc with a pale centre stuck on its middle, which looks like a pasted blob rather than a flame."
   - What the tiles and save XML show: Save XML confirms these are unmodified vanilla `ThingDefOf.Fire` instances (`Fire55928` at `(16, 0, 70)` on `Hay55530` in Station 6, and small grass `Fire` instances in Station 1) rendered with vanilla RimWorld `Things/Special/Fire/FireA..C` sprites. Ignition does not alter `ThingDefOf.Fire` textures.

### Station 2 Plumes
3. **Vanilla RimWorld early-morning `SectionLayer_SunShadows` over smoke** (`look/02_Plumes/t65_x21_z19.png`, cells `21,19,4,3`; also `t45`, `t46`, `t55`, `t75`, `t84`, `t85`, `t95`):
   - Judge claim: "The grass smoke has hard straight polygon edges: a vertical seam at x≈345 and a sharp diagonal edge from the left-middle up to the upper-right cut the haze into a visible triangle instead of a soft cloud."
   - What the tile shows: Pixel measurement locates the vertical step at world `x = 21.787` (`29 - 7.208`), the horizontal step at world `z = 22.208` (`25 - 2.781`), and the diagonal edge at `-21.0°` (`slope = 0.384 = 2.781 / 7.208`) — the exact 6:00 AM sun shadow projection of the two 7x7 roofed granite rooms at `(29..35, 17..23)` and `(29..35, 25..31)`. Isolating the neutral-grey smoke channel (`B - 0.55*R`) shows continuous soft billowing smoke with zero polygon cuts. Already ruled out in `HOLDER.run-1797016048` and `RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_VANILLA_ART_FAULTS` (#4).
4. **Vanilla RimWorld `Terrain/Surfaces/Soil` world-UV wrap seams** (`look/02_Plumes/t101_x5_z31.png`, cells `5,31,4,2`, plus `t105`, `t109`, `t83`, `t93`; and Station 4 `look/04_Red_sky/t41_x125_z70.png`, cells `125,70,4,3`, plus `t45`, `t49`, `t53`):
   - Judge claim: "A thin, hard horizontal seam runs across the ground ... and a matching vertical seam runs down the middle" / "A straight, hard vertical seam runs down the soil at about 695 px from the left edge".
   - What the tiles show: Pixel measurement locates straight texture steps at world `z = 32.729` (Station 2) and world `x = 127.617` (Station 4) across bare unmodified `Soil` with zero Ignition smoke, ash, or ground-tint overlays drawn at those coordinates. Already ruled out in `RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_VANILLA_ART_FAULTS` (#5).

### Station 3 Ash
5. **Vanilla `map.sandGrid` (`SectionLayer_Sand`) cell-grid boundaries on sand caches** (`look/03_Ash/t03_x77_z1.png`, cells `77,1,4,3`; `look/03_Ash/t37_x69_z19.png`, cells `69,19,4,3`; `look/03_Ash/t44_x73_z22.png`, cells `73,22,4,3`):
   - Judge claim: "south pale sandy patch is split by hard straight seams, one vertical at about x=575 and one horizontal at about y=190" / "north pale sandy patch ... has a hard vertical seam at about x=575" / "Inside the soft pale sandy cache patch ... a lighter rectangle with hard straight edges".
   - What the tiles and code show: `MovingDunes` `SectionLayer_DuneSand` is inactive on non-dune maps; these pale patches are rendered solely by unmodified vanilla RimWorld `SectionLayer_Sand` from `sc_ash.py`'s `3x3` `sandGrid.SetDepth(c, 1f)` cache blocks at `(78..80, 2..4)` and `(70..72, 22..24)`. Measured pixel steps fall at exact integer cell boundaries (`x = 78.000/79.000, z = 4.000` and `x = 70.000/71.000`). Already ruled out in `RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_VANILLA_ART_FAULTS` (#6).
6. **Vanilla `Plant_Bush`** (`look/03_Ash/t25_x69_z13.png`, cells `69,13,4,3`):
   - Judge claim: "The bush between the stacks (centre, below the wood log) is a blurry, flat-edged olive square blob with no leaf shape".
   - What the tile and save XML show: `(71, 0, 15)` is an unmodified vanilla `Plant_Bush` (`growth = 0.15`, `Plants_Wild_General.xml`). Already filed in `RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_VANILLA_ART_FAULTS` (#7).

### Station 4 Red sky
7. **Vanilla `SteamGeyser` outside station rectangle** (`look/04_Red_sky/t08_x121_z58.png`, cells `121,58,4,3`):
   - Judge claim: "At the left edge of the picture, beside the left pool, a tan sandy patch with nearly straight edges holds a solid black round hole; it looks like a pasted blob that nothing at this station explains."
   - What the tile and save XML show: Save XML confirms `SteamGeyser50761` sits at `(119, 0, 60)`, outside Station 4's staged rect (`x >= 121`), visible only in the 1-cell tile capture margin. Already filed in `RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_VANILLA_ART_FAULTS` (#8).

### Station 6 Blast
8. **Vanilla Pawn `Graphic_Shadow` 6:00 AM sun shadow across lingering smoke** (`look/06_Blast/t38_x9_z69.png`, cells `9,69,4,3`; `look/06_Blast/t39_x13_z69.png`, cells `13,69,4,3`):
   - Judge claim: "A pale grey see-through haze with a hard straight diagonal edge lies over the ground east of the shed (right half), carrying on into t39; it looks like leftover smoke or a pasted wedge".
   - What the tiles show: The lingering blast smoke itself is intentional (and `walk_stage.json` has been updated to describe it accurately), while the straight diagonal edge at `-21.1°` running from `(14.5, 71.4)` to `(11.6, 70.3)` is unmodified vanilla RimWorld `Graphic_Shadow` (`0.4 * (-7.208, -2.781) = (-2.88, -1.11)`) cast by colonist Prodigy at 6:00 AM. Isolating the grey-smoke channel (`B - 0.55*R`) shows soft cloud edges with zero diagonal cut.
9. **Charred east granite door already painted `RM_IgnitionSoot_Charred`** (`look/06_Blast/t38_x9_z69.png`, cells `9,69,4,3`):
   - Judge claim: "The shut east door of the shed (centre) is plain mid-brown with no charring, while the wall cells directly above and below it are charred dark".
   - What the tile and save XML show: Save XML confirms `Door55547` at `(10, 0, 70)` carries `<paintColorDef>RM_IgnitionSoot_Charred</paintColorDef>`. Pixel sampling measures door centre RGB `[38.9, 25.9, 15.2]`, darker than the adjacent charred granite wall bricks (`[49.1, 31.7, 19.0]`) and far darker than uncharred granite (`[74.9, 53.2, 33.8]`). Already ruled out in `RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_VANILLA_ART_FAULTS` (#12).
