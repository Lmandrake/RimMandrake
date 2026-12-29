## spec

Parent: `RIMMANDRAKE_PORT_EVERY_MOD_SCENE_TO_LIBRARY_AND_RANGE`, whose spec reads "Port each mod's live tests, one bundle for each mod, in the order in which mods next reach a live visit". Design: `design/specs/2026-12-10-lean-live-visits/design.md`, Part G and §The rules of a live scene.
Method: `src/RimMandrake/rimflow/roles/builder.md` §The live plan, "The range and the rehearsal"; scene fields: `src/RimMandrake/rimflow/roles/designer_scene_contract.md` §Each scene on the quiet range. Shared code (landed): `design/specs/2026-12-10-quiet-range/boundary.md`. Templates: `src/RimMandrake/UtilityCreatures/range_scenes.py`, `src/RimMandrake/Ignition/scenes/range_scenes.py`.

Ignition on 2026-12-11: 13 scenarios, 24 runs, 27 bars in `design/concepts/Ignition/version/live_plan.md`; the runs stage through `src/RimMandrake/Utils/scene.py`, `src/RimMandrake/Ignition/scenes/dn_calm_air.py`, `src/RimMandrake/Ignition/scenes/dn_steady_works.py`, `src/RimMandrake/Ignition/scenes/dn_turn_north.py`.

- Apply the four rules of a live scene (cover, diagnostic, few, spoiled is not failed). Cut scenes that only walk the same code path as another.
- Write `design/concepts/Ignition/version/range.json`: each scene's `size`, `disturbs`, `interferers`, `reads_needs` and `module`.
- Write the adapter (`stage(session, bay)`, `read(session, staged)`) on the scene library, with its offline selftest.
- Delete the old staging code that the adapter replaces; convert nothing that the rules cut. Narrow each check's declaration in `exercises.json` to what its readings decide.
- Rehearse on a free game (`python3 src/RimMandrake/Utils/range_live.py rehearse Ignition --game <game>`) and publish `design/concepts/Ignition/version/range_rehearsal.json`.
- Write the count of scenes before and after in the port's record.

`range.json` and the adapter `src/RimMandrake/Ignition/scenes/range_scenes.py` exist. Left: rehearse on the current range (stale since the fingerprint changed at c397b1266a), and delete the staging that the adapter replaces (standalone entry points of `scenes/dn_*.py`, `northstar/`). The Ignition 0.2.0 walk holds ArchSmall on 2026-12-11.

## verify

Acceptance test: `python3 src/RimMandrake/Utils/range_live.py check Ignition` exits 0 (every scene rehearsed on the current range); a grep finds no staging code of Ignition outside its range adapter and the scene library; the port's record holds the count of scenes before and after.
