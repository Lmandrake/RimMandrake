# RIMMANDRAKE_DRIVE_WRECKEDMACHINES_IN_GAME_VISIT_ONE_SHARE_TWO

WreckedMachines Stage 6: in-game visit 1, a share run on ArchSmall for 4 undecided checks beside its driver (launched by the Dispatch step)

Filed by the Dispatch step (maturation_dispatch.py): delegated: maturation_dispatch.py; in-game visit 1 is open with 4 undecided checks a free game can run (sc_study_opens_first_project, sc_second_study, sc_repair_on_machine, sc_three_looks_rows), its driver rm-detached-bench-rimmandrake-drive-wreckedmachines-in-gam-1797147450 live on another game, ArchSmall free, measured 2026-12-13 12:16 AM PST

## refs
none: a live run of the Maturation Pipeline; its brief (maturation.py brief) names the mod, the game, the checks and the visit folder it writes

## spec
The brief that the launcher writes for this item (RM_BRIEF): run the checks it names on the game it names and record one row per run in the visit's rows.jsonl.

## verify
`python3 src/RimMandrake/rimflow/maturation.py next <Mod>` reads the visit's record against the files.

## criteria
- each check the brief names has a row of this run, classed when not PASS
- the game's bridge and driver lock released at the end
