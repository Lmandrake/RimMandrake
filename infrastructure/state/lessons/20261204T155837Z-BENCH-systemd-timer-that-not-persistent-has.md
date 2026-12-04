A systemd timer that is not Persistent has an empty LastTriggerUSec after a boot until its first firing (OnBootSec). A liveness check that reads 'no last firing' as dead raises a false alarm after every reboot; wait one max_age from ActiveEnterTimestamp first (deadman_check.just_restarted, 2026-12-04).
item: RIMMANDRAKE_SWEEP_DEAD_RUN_CLONES_FINISH_NEVER_RAN
home: src/RimMandrake/Utils/deadman_check.py
