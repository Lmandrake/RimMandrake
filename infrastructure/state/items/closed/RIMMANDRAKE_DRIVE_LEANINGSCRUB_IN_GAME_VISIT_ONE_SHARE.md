# RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_VISIT_ONE_SHARE

LeaningScrub Stage 6: in-game visit 1, a share run on ArchBig for 40 undecided checks beside its driver (launched by the Dispatch step)

Filed by the Dispatch step (maturation_dispatch.py): delegated: maturation_dispatch.py; in-game visit 1 is open with 40 undecided checks a free game can run (sc_tree_traces, sc_native_cast, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, sc_ruins, sc_vaporator, sc_camps, sc_stamping, sc_maker, sc_pyre_beliefs, sc_pyre_ritual, sc_settings, sc_cuts, sc_colony_walk, sc_removed_save_preservation, sc_acoustic_payload, sc_proximity_hatch, ix_route_growth, ix_conceal_hunt, ix_materials, ix_fire_accountability, ix_ecology_places, floor_runtime, floor_persistence, floor_payload, floor_visual, floor_recovery, sc_economy_production_observer), its driver rm-detached-bench-rimmandrake-drive-leaningscrub-in-game-a-1797186343 live on another game, ArchBig free, measured 2026-12-13 12:39 PM PST

## refs
none: a live run of the Maturation Pipeline; its brief (maturation.py brief) names the mod, the game, the checks and the visit folder it writes

## spec
The brief that the launcher writes for this item (RM_BRIEF): run the checks it names on the game it names and record one row per run in the visit's rows.jsonl.

## verify
`python3 src/RimMandrake/rimflow/maturation.py next <Mod>` reads the visit's record against the files.

## criteria
- each check the brief names has a row of this run, classed when not PASS
- the game's bridge and driver lock released at the end
