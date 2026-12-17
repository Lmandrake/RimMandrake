# RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_VISIT_ONE_SHARE_FOUR

LeaningScrub Stage 6: in-game visit 1, a share run on ArchBig for 5 undecided checks beside its driver (launched by the Dispatch step)

Filed by the Dispatch step (maturation_dispatch.py): delegated: maturation_dispatch.py; in-game visit 1 is open with 5 undecided checks a free game can run (sc_gale_exposure, sc_raid_weight, sc_scent, sc_fire_bias, sc_stall_wait), its driver rm-detached-bench-rimmandrake-drive-leaningscrub-in-game-a-1797186343 live on another game, ArchBig free, measured 2026-12-13 7:58 PM PST

## refs
none: a live run of the Maturation Pipeline; its brief (maturation.py brief) names the mod, the game, the checks and the visit folder it writes

## spec
The brief that the launcher writes for this item (RM_BRIEF): run the checks it names on the game it names and record one row per run in the visit's rows.jsonl.

## verify
`python3 src/RimMandrake/rimflow/maturation.py next <Mod>` reads the visit's record against the files.

## criteria
- each check the brief names has a row of this run, classed when not PASS
- the game's bridge and driver lock released at the end
