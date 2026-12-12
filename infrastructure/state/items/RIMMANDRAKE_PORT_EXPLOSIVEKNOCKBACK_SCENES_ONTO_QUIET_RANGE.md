## spec

Parent: `RIMMANDRAKE_PORT_EVERY_MOD_SCENE_TO_LIBRARY_AND_RANGE`, whose spec reads "Port each mod's live tests, one bundle for each mod, in the order in which mods next reach a live visit". Design: `design/specs/2026-12-10-lean-live-visits/design.md`, Part G and §The rules of a live scene.
Method: `src/RimMandrake/rimflow/roles/builder.md` §The live plan, "The range and the rehearsal"; scene fields: `src/RimMandrake/rimflow/roles/designer_scene_contract.md` §Each scene on the quiet range. Shared code (landed): `design/specs/2026-12-10-quiet-range/boundary.md`. Templates: `src/RimMandrake/UtilityCreatures/range_scenes.py`, `src/RimMandrake/Ignition/scenes/range_scenes.py`.

ExplosiveKnockback on 2026-12-11: 7 scenarios, 43 runs, 70 bars in `design/concepts/ExplosiveKnockback/version/live_plan.md`; the runs stage through the files the notes name.

- Apply the four rules of a live scene (cover, diagnostic, few, spoiled is not failed). Cut scenes that only walk the same code path as another.
- Write `design/concepts/ExplosiveKnockback/version/range.json`: each scene's `size`, `disturbs`, `interferers`, `reads_needs` and `module`.
- Write the adapter (`stage(session, bay)`, `read(session, staged)`) on the scene library, with its offline selftest.
- Delete the old staging code that the adapter replaces; convert nothing that the rules cut. Narrow each check's declaration in `exercises.json` to what its readings decide.
- Rehearse on a free game (`python3 src/RimMandrake/Utils/range_live.py rehearse ExplosiveKnockback --game <game>`) and publish `design/concepts/ExplosiveKnockback/version/range_rehearsal.json`.
- Write the count of scenes before and after in the port's record.

The test table's commands name no Python file; the mod folder holds `proof/`, `proof_build_gate.py` and `validation.py`. A repair run (`RIMMANDRAKE_REPAIR_EXPLOSIVEKNOCKBACK_FORM_REFUSAL_AT_RUN_TWO`) works the mod on 2026-12-11.

## verify

Acceptance test: `python3 src/RimMandrake/Utils/range_live.py check ExplosiveKnockback` exits 0 (every scene rehearsed on the current range); a grep finds no staging code of ExplosiveKnockback outside its range adapter and the scene library; the port's record holds the count of scenes before and after.
