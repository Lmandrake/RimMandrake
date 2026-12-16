A pgrep -f pattern must match the real command line: worker loops started as ./worker.sh N do not match 'waste_run/worker.sh', so a relaunch script that waited on that pattern saw zero loops and started 12 more beside the 12 running (2026-12-16).
home: NONE
