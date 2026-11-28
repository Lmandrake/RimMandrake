# RIMMANDRAKE_SCRIPT_DIRECT_SUN_SCENES_EACH_WITH_ITS_FOIL

Filed by the Designer at stage 3 of Direct Sun 0.1.0 (run `rm-role-designer-1795885290`, 2026-11-28). The name: each
scene has a control beside it (a foil) that must read the shade, the light or the dash as absent.

## spec

Write the entry points that `design/concepts/DirectSun/scenes.json` names, in a new proof script
`src/RimMandrake/CreatureBehaviors/live_direct_sun_scenes.py`, one function `scene_<name>` per scene. The design of each
scene is its row in `scenes.json`: `start`, `action`, `expect`, `control` and `restore`. The bar that each scene
decides is in `design/concepts/DirectSun/tree.json`; the order is `design/concepts/DirectSun/plan.md` ("order").

- 15 acceptance scenes, 1 interaction scene and the exploration scene `sc_low_sun_flood` have no entry point today;
  each names this item as `entry_point_item`. Four scenes use functions that exist: `live_direct_sun_angle.py`
  `still_sun_row`, `same_numbers_row`, `air_heat_row`, and `live_tree_crowns.py` `main`.
- Each entry point asserts its start state before it acts, and runs its control in the same pass.
- Reuse the tools of `live_direct_sun_angle.py` (`shadegrid_read`, `SunOffsetFor`, the staging of `stage_and_read`),
  `live_tree_crowns.py` and `live_shade_spread.py`.
- A generic bridge read that a scene needs and that does not exist (the rendered-shadow layer's cells, a camera read)
  is built in the bridge's C#, test first, with no test and no scene of this mod in C#.
- Nine scenes read parts that 0.1.0 has not built yet (the mountain layer, its drawing, the light share, their
  readouts); write each with the build of the part it reads.
- A reset is the harness's job. A reset is not part of this item.

## acceptance test

A presence test, not a behaviour test. Seen red on `c846ec75b5` (2026-11-28, exit 1, `missing 16`); it passes with
`missing 0` and exit 0. The same command is the item's `--effect`.

    python3 -c "import json,sys; sys.path.insert(0,'src/RimMandrake/rimflow'); import designer_stage as D; s=json.load(open('design/concepts/DirectSun/scenes.json')); m=[x['id'] for x in s['scenes'] if x.get('kind')!='exploration' and not D.entry_point_exists('.', x.get('entry_point'))]; print('missing', len(m), m); sys.exit(1 if m else 0)"

## verify

The tester reads, at the first in-game visit, that each scene asserts its start and runs its control in the same pass.
