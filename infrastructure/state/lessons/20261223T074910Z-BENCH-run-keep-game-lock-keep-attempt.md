A run keep (game_lock keep --attempt) refuses every other take, but the queue check in game_lock.claim runs before the keep check, and a kept place never blocks a claim: a waiter that queues after the keep stands ahead of the kept-for run, which then reads QUEUED while the waiter reads HELD, for up to RESERVE_S (30 min). A launcher that keeps a game for a run must also write the run's kept place with a ticket id older than every live ticket (harness/shared_queue.py p_reserve).
item: RIMMANDRAKE_BUILD_SHARED_QUEUE_MOVER_HANSOLO_RUNS
home: NONE
