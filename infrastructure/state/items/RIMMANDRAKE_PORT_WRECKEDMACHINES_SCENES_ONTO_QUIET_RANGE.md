## spec

Parent: `RIMMANDRAKE_PORT_EVERY_MOD_SCENE_TO_LIBRARY_AND_RANGE`, whose spec reads "Port each mod's live tests, one bundle for each mod, in the order in which mods next reach a live visit". Design: `design/specs/2026-12-10-lean-live-visits/design.md`, Part G and §The rules of a live scene.
Method: `src/RimMandrake/rimflow/roles/builder.md` §The live plan, "The range and the rehearsal"; scene fields: `src/RimMandrake/rimflow/roles/designer_scene_contract.md` §Each scene on the quiet range. Shared code (landed): `design/specs/2026-12-10-quiet-range/boundary.md`. Templates: `src/RimMandrake/UtilityCreatures/range_scenes.py`, `src/RimMandrake/Ignition/scenes/range_scenes.py`.

WreckedMachines on 2026-12-11: 3 scenarios, 27 runs, 23 bars in `design/concepts/WreckedMachines/version/live_plan.md`; the runs stage through `src/RimMandrake/WreckedMachines/validation.py`.

- Apply the four rules of a live scene (cover, diagnostic, few, spoiled is not failed). Cut scenes that only walk the same code path as another.
- Write `design/concepts/WreckedMachines/version/range.json`: each scene's `size`, `disturbs`, `interferers`, `reads_needs` and `module`.
- Write the adapter (`stage(session, bay)`, `read(session, staged)`) on the scene library, with its offline selftest.
- Delete the old staging code that the adapter replaces; convert nothing that the rules cut. Narrow each check's declaration in `exercises.json` to what its readings decide.
- Rehearse on a free game (`python3 src/RimMandrake/Utils/range_live.py rehearse WreckedMachines --game <game>`) and publish `design/concepts/WreckedMachines/version/range_rehearsal.json`.
- Write the count of scenes before and after in the port's record.

Three runs generate maps (`sc_ruin_holds_wrecks`, `sc_rare_wreck_ordinary_map`, `sc_caravan_wreck_home`); no bay holds them. Two runs need another mod list (`sc_study_without_research_reinvented` on `wreckedmachines_no_research_reinvented`, `sc_cannery_tier` on `wreckedmachines_cannery`). Decide, and add to the scene library where needed, a range scene that generates its own map in `read`, and how a second mod list is rehearsed. The 27 runs are modcheck chains whose start, act and read share one local state in one function: each needs its own stage and read halves.

## verify

Acceptance test: `python3 src/RimMandrake/Utils/range_live.py check WreckedMachines` exits 0 (every scene rehearsed on the current range); a grep finds no staging code of WreckedMachines outside its range adapter and the scene library; the port's record holds the count of scenes before and after.
