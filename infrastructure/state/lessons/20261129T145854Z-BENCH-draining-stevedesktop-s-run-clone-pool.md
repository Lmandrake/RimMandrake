Draining SteveDesktop's run-clone pool: a detached run's unit can end while its finish step (detached_helper.py finish, then publish.py) still runs with its cwd in the pool clone for about a minute. Wait for no process cwd under ~/rm/runs/clones (pool_on_root.sh refuses on it), not only for no active rm-detached-* unit. Seen 2026-11-29 06:40 PST: units 0, 8 processes still in RIMMANDRAKE_READ_FIX_7FFA0EB703_WITH_FRESH_EYES.det.
item: RIMMANDRAKE_WIDEN_STEVEDESKTOP_WORK_DISK_EIGHTY_GIG_CAPS_RUNS
home: infrastructure/stevedesktop/RUNBOOK.md
