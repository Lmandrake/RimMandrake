A mod that drops an animal's command (or any multi-step order) when another job starts must ignore vanilla's one-tick Wait_MaintainPosture: Pawn_JobTracker.EndCurrentJob starts it after every Succeeded job of a pawn that is not moving, so a StartJob-prefix 'interruption' check without that exception kills every order after its first step (UtilityCreatures Stage 6 visit 1).
item: RIMMANDRAKE_DRIVE_UTILITYCREATURES_IN_GAME_ACCEPTANCE_VISIT_ONE
home: skills/rimworld-modding
