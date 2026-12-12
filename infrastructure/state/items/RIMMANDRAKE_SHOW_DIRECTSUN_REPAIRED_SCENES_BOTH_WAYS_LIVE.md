# RIMMANDRAKE_SHOW_DIRECTSUN_REPAIRED_SCENES_BOTH_WAYS_LIVE

DirectSun 0.1.0, Stage 6 work, game-only (needs game-up). Caused by RIMMANDRAKE_ROUTE_DIRECTSUN_VISIT_ONE_FAILURES_BACK.

## What is owed

In-game visit 1 ended with eleven lines not counted. The steward run classed each line as a wrong check
(HARNESS) or a wrong scene (SITE) and repaired it offline. No game was free to the steward, so no repair
was shown both ways live. A repaired check counts only after it reads FAIL on a planted fault and PASS on
the real build in the same sitting. This item owns those lines until the next in-game visit shows them.

The repairs are in `src/RimMandrake/CreatureBehaviors/live_direct_sun_scenes.py` at 96466010b1 and
2d946b01bd. The toy world `src/RimMandrake/CreatureBehaviors/selftest_live_direct_sun_scenes.py` reads
85 of 85 components PASS. The parent scenes read red there: lee awning up-sun cell, forest 28 %, drafted
colonist 95 % off the line, settings heat part absent, crops lee = open, panels and band 0 at night,
readouts moving '', sand 1.00/1.00, and camp 0 vs 0.

One mod fault was found and fixed: a long-shade mast's lee read 'shade tent', not 'lee' (b85e76511b,
`python3 src/RimMandrake/Utils/selftest_sun_heat.py --require "shade readout: a mast's lee reads lee, a tent's footprint shade tent (sc_readouts_name_cause)"`,
red rc 1 on the parent, green rc 0).

## Each line, its repair, and a plant that shows it red

Run each scene with `bridge: src/RimMandrake/CreatureBehaviors/live_direct_sun_scenes.py <scene>`. Run
each plant with the visit's planter (`design/concepts/DirectSun/version/in_game/visit_1/planted.py
<scene> <row>`, which turns the row off for the run and restores it). Record both readings in the row's
`repair.planted`.

| check | class | repair | plant (expect FAIL) |
|---|---|---|---|
| sc_lee_of_solids | HARNESS | up-sun control cell taken past the 3x3 awning's footprint | directionalShadeEnabled off |
| sc_sand_glare | HARNESS | staged at E 25-35, where a wall casts a lee (no lee at E high) | sandGlareEnabled off |
| sc_colonist_shade_path | HARNESS | the drafted colonist is drafted and held before its walk | sunPathingEnabled off (the undrafted colonist walks straight) |
| sc_settings_each_off | HARNESS | the camp colonist is held, so the heat part stays | mountainShadeEnabled off for the whole scene (its own part reads absent with the row on) |
| sc_readouts_name_cause | HARNESS + MOD | the moving-shade cell is read from the harrok's place after the advance; the mod fix above | the parent DLL of b85e76511b deployed (the mast reads 'shade tent') |
| sc_forest_floor | SITE | the stand is RM_Greentide; casters are read by drawn size | treeCanopyShadeEnabled off |
| sc_panels_in_shade | SITE | panels on squares read open first; the part panel has a wall row up-sun | shadeTakesLightEnabled off |
| sc_crops_in_shade | SITE | the map is put at local day; the high tile's lee is a long-shade mast | shadeTakesLightEnabled off |
| sc_whole_mountain_camp | SITE | the map is put at local day; the camp cells are cleared of rock | mountainShadeEnabled off |
| sc_mountain_mined_and_unroofed | HARNESS | the repaired scene read PASS 4 of 4 in visit 1 | the row off reads UNMEASURED: find a state known bad (a mined cell left roofed) or keep it not counted with the reason |
| sc_band_takes_heat_and_light | HARNESS | the repaired scene read PASS 3 of 3 in visit 1 | the row off reads UNMEASURED: as above |

`sc_mountain_band_drawn` was spoiled (COULD NOT LOOK) and reruns as usual.

## Also owed live

- A red-seen record (`maturation.py red-seen DirectSun <test id> --patch <fault>`) for every `sc_*` decider in
  `live_direct_sun_scenes.py`. Every decider in that file is a `bridge:` command, so its red run needs a live
  game; the fault goes in code the scene runs from the tree, or in a built and deployed faulted mod.
- The mod changed after visit 1 (b85e76511b: a mast's lee reads 'lee'; cb63f38e6d, a fresh reader's fix:
  shadow samples stop at the tip, and felled crowns clear on time). The next visit deploys and runs on that build.

## Acceptance

The next in-game visit's rows show each line above as PASS on the real build with a planted FAIL in
`repair.planted`, or as not counted with the reason the plant cannot be made. The acceptance command is
`python3 src/RimMandrake/rimflow/maturation.py next DirectSun --json`; its exit reading must name none
of these checks as not counted for a missing planted reading. Close this item when that holds.

## spec
design/specs/2026-11-13-maturation-pipeline.md §4 Stage 6 (a repaired check counts only when shown both ways in the sitting).

## criteria
Each check in the table above reads PASS on the real build beside a planted FAIL in the same visit, or stays not
counted with the reason no plant can be made.

## verify
python3 src/RimMandrake/rimflow/maturation.py next DirectSun --json

## refs
file: src/RimMandrake/CreatureBehaviors/live_direct_sun_scenes.py
file: design/concepts/DirectSun/version/in_game/visit_1/planted.py
file: design/concepts/DirectSun/version/in_game/visit_1/rows.jsonl
