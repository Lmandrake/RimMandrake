A JobDriver toil action that can kill or down its own pawn (a tree fall, an explosion, a self-hit) must return when ended || pawn.Dead || pawn.Destroyed before ReadyForNextToil: a killed pawn's stances are null and JobDriver.TryActuallyStartNextToil reads pawn.stances first, so the NRE logs as 'Exception in JobDriver tick' and makes walk_stage read NOT READY on any mod list that loads the job (RM_JobDriver_GnawTreeBase, fixed ef4016d9).
item: RIMMANDRAKE_FIX_IGNITION_OPEN_BEFORE_VISIT_THREE_RUN_TWO
home: skills/rimworld-modding/references/project-engine-facts.md
