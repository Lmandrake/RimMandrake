A program launch (detached_helper.py launch --by-program) whose run reads state in this machine's RM_DISPATCHER_STATE must pass --host local; without it the work router may place the run on SteveDesktop, where that state is empty and the run gets a false answer (quiet_scan next said YIELD with no pick, 2026-12-16; fixed f57f30a37073).
item: RIMMANDRAKE_RESTART_QUIET_FILE_SCAN_3580_NEVER_READ
home: src/RimMandrake/rimflow/roles/code_review.md or skills/using-stevedesktop
