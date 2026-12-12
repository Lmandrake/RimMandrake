# RIMMANDRAKE_DRIVE_EXPLOSIVEKNOCKBACK_IN_GAME_VISIT_ONE_RUN_THREE

ExplosiveKnockback Stage 6: in-game acceptance visit 1, one live driver on the bridge (launched by the Dispatch step)

Filed by the Dispatch step (maturation_dispatch.py): delegated: maturation_dispatch.py; in-game visit 1 is owed (no visit_1 folder), nothing live or recorded on it, no other live-game driver, the bridge takeable, measured 2026-12-11 11:00 PM PST

## refs
none: a live run of the Maturation Pipeline; its brief (maturation.py brief) names the mod, the game, the checks and the visit folder it writes

## spec
The brief that the launcher writes for this item (RM_BRIEF): run the checks it names on the game it names and record one row per run in the visit's rows.jsonl.

## verify
`python3 src/RimMandrake/rimflow/maturation.py next <Mod>` reads the visit's record against the files.

## criteria
- each check the brief names has a row of this run, classed when not PASS
- the game's bridge and driver lock released at the end
