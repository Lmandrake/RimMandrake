# RIMMANDRAKE_DRIVE_GRAFFITI_IN_GAME_VISIT_ONE_SHARE

Graffiti Stage 6: in-game visit 1, a share run on ArchSmall for 12 undecided checks beside its driver (launched by the Dispatch step)

Filed by the Dispatch step (maturation_dispatch.py): delegated: maturation_dispatch.py; in-game visit 1 is open with 12 undecided checks a free game can run (sc_temperament, sc_settings, sc_weathered_raid_mark, H1_IDEO_RELOAD, sc_fight_giver, sc_reread_clock, sc_mood_returns_to_zero, sc_exit_tag_held_pawn, sc_pressure_points_read, sc_visit_orders, sc_marks_survive_reload, sc_breach_pick_read), its driver rm-detached-bench-rimmandrake-drive-graffiti-in-game-accep-1796544344 live on another game, ArchSmall free, measured 2026-12-06 1:08 AM PST

## refs
none: a live run of the Maturation Pipeline; its brief (maturation.py brief) names the mod, the game, the checks and the visit folder it writes

## spec
The brief that the launcher writes for this item (RM_BRIEF): run the checks it names on the game it names and record one row per run in the visit's rows.jsonl.

## verify
`python3 src/RimMandrake/rimflow/maturation.py next <Mod>` reads the visit's record against the files.

## criteria
- each check the brief names has a row of this run, classed when not PASS
- the game's bridge and driver lock released at the end
