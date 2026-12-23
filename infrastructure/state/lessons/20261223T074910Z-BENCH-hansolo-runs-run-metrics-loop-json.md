In HanSolo, runs/<run>/metrics/loop.json is not tracked in git (each machine owns its copy), while run.env, STOP and GAMES.md are tracked: moving a run between machines must set loop.json on BOTH sides by hand (source: moved, target: arrived); a STOP written on the source reaches the target through git unless it is removed there.
item: RIMMANDRAKE_BUILD_SHARED_QUEUE_MOVER_HANSOLO_RUNS
home: NONE
