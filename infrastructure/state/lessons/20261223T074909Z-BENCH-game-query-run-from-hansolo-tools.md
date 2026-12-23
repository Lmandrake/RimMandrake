A game query run from a HanSolo tools snapshot on Guardian reads the wrong lock roots: the snapshot lacks infrastructure/stevedesktop/testcentre_env.sh, so it read Steve2 and Steve3 FREE while the runner clone read both HELD (2026-12-23 05:31Z). Query the far machine from its RM clone (~/rm/bench on Archmagi; ~/rm/runner on Guardian, after unset RM_INSTANCES_ROOT and sourcing testcentre_env.sh), as game_wait._far_cmd does.
item: RIMMANDRAKE_BUILD_SHARED_QUEUE_MOVER_HANSOLO_RUNS
home: NONE
