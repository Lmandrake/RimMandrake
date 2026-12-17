# RIMMANDRAKE_DRIVE_DIRECTSUN_IN_GAME_VISIT_TWO_SHARE

DirectSun Stage 6: in-game visit 2, a share run on ArchSmall for 1 undecided checks beside its driver (launched by the Dispatch step)

Filed by the Dispatch step (maturation_dispatch.py): delegated: maturation_dispatch.py; in-game visit 2 is open with 1 undecided checks a free game can run (sc_readouts_name_cause), its driver rm-detached-bench-rimmandrake-drive-directsun-in-game-visi-1797232618 live on another game, ArchSmall free, measured 2026-12-14 9:41 AM PST

## refs
none: a live run of the Maturation Pipeline; its brief (maturation.py brief) names the mod, the game, the checks and the visit folder it writes

## spec
The brief that the launcher writes for this item (RM_BRIEF): run the checks it names on the game it names and record one row per run in the visit's rows.jsonl.

## verify
`python3 src/RimMandrake/rimflow/maturation.py next <Mod>` reads the visit's record against the files.

## criteria
- each check the brief names has a row of this run, classed when not PASS
- the game's bridge and driver lock released at the end
