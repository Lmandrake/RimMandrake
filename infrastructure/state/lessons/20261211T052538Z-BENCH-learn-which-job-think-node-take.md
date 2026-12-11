To learn which job and think node take an animal (or any pawn) mid-scene, switch on vanilla's per-pawn job log through the bridge: rimworld/execute_debug_action path 'Actions\T: Toggle Job Logging' with pawnId 'Thing_<id from jawa/list_pawns>' (the bare id is refused). Player.log then holds each StartJob with its jobGiver and each EndCurrentJob with its condition. A give-up that the mod classes only as 'OtherJob' is unnamed without it (UtilityCreatures visit 2).

Found in the sitting of 2026-12-10: the job-log switch is not saved, so a scene that saves and loads loses the log; turn it on again after the load or the second half of the scene is untraced. The lines of a colonist carry the short name of the pawn (Hyf: StartJob ...), the lines of an animal carry its thing id; grep a colonist by job name, not by id.
item: RIMMANDRAKE_DRIVE_UTILITYCREATURES_IN_GAME_ACCEPTANCE_VISIT_TWO
home: skills/rimbridge/references/pawn-authoring.md
