multiprocessing.Pool.map waits for ever when the kernel kills a worker for memory (a detached run has a memory cgroup). Use concurrent.futures.ProcessPoolExecutor: a dead worker raises BrokenProcessPool at once. Read the oom_kill count in memory.events of the unit's cgroup when a pool stands still.
item: RIMMANDRAKE_DROID_VOICE_REMIX_FEED_REAL_DROID_RECORDINGS_TO
