On SteveDesktop a systemd unit that itself launches a run (a kick, a return, a timer) must carry detached_helper.machine_setenv(): the launched unit takes the machine settings only from its launcher's environment. left_open_continue.kick_argv carried none, so a resumed run published with no RM_TREECHECK_KEPT_ROOT and left 11.4 GB of check trees on the 80 GB work disk (pool read SHORT, 2026-12-10). Check a new launching unit's argv for machine_setenv before landing it.
item: LIVE_RESTORE_RM_POOL_ROOM
home: src/RimMandrake/rimflow/detached_helper.py MACHINE_ENV comment
