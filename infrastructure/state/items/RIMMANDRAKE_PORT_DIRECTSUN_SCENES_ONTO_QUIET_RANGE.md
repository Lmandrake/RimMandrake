## spec

Parent: `RIMMANDRAKE_PORT_EVERY_MOD_SCENE_TO_LIBRARY_AND_RANGE`, whose spec reads "Port each mod's live tests, one bundle for each mod, in the order in which mods next reach a live visit". Design: `design/specs/2026-12-10-lean-live-visits/design.md`, Part G and §The rules of a live scene.
Method: `src/RimMandrake/rimflow/roles/builder.md` §The live plan, "The range and the rehearsal"; scene fields: `src/RimMandrake/rimflow/roles/designer_scene_contract.md` §Each scene on the quiet range. Shared code (landed): `design/specs/2026-12-10-quiet-range/boundary.md`. Templates: `src/RimMandrake/UtilityCreatures/range_scenes.py`, `src/RimMandrake/Ignition/scenes/range_scenes.py`.

DirectSun on 2026-12-11: 5 scenarios, 22 runs, 35 bars in `design/concepts/DirectSun/version/live_plan.md`; the runs stage through `src/RimMandrake/CreatureBehaviors/live_direct_sun_scenes.py`, `src/RimMandrake/CreatureBehaviors/live_direct_sun_angle.py`, `src/RimMandrake/CreatureBehaviors/live_tree_crowns.py`.

- Apply the four rules of a live scene (cover, diagnostic, few, spoiled is not failed). Cut scenes that only walk the same code path as another.
- Write `design/concepts/DirectSun/version/range.json`: each scene's `size`, `disturbs`, `interferers`, `reads_needs` and `module`.
- Write the adapter (`stage(session, bay)`, `read(session, staged)`) on the scene library, with its offline selftest.
- Delete the old staging code that the adapter replaces; convert nothing that the rules cut. Narrow each check's declaration in `exercises.json` to what its readings decide.
- Rehearse on a free game (`python3 src/RimMandrake/Utils/range_live.py rehearse DirectSun --game <game>`) and publish `design/concepts/DirectSun/version/range_rehearsal.json`.
- Write the count of scenes before and after in the port's record.

The runs stage through `src/RimMandrake/CreatureBehaviors/live_direct_sun_scenes.py`, `live_direct_sun_angle.py` and `live_tree_crowns.py`. Visit 1 (`RIMMANDRAKE_DRIVE_DIRECTSUN_IN_GAME_ACCEPTANCE_VISIT_ONE`) runs on that code on 2026-12-11: port after that visit ends.

## verify

Acceptance test: `python3 src/RimMandrake/Utils/range_live.py check DirectSun` exits 0 (every scene rehearsed on the current range); a grep finds no staging code of DirectSun outside its range adapter and the scene library; the port's record holds the count of scenes before and after.
