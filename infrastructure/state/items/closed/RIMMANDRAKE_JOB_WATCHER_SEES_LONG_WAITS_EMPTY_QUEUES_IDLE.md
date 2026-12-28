# RIMMANDRAKE_JOB_WATCHER_SEES_LONG_WAITS_EMPTY_QUEUES_IDLE

## What the card said

<!-- answered 2026-12-25T23:54:08Z; recorded by `file` (OWNER); written by rimflow, never by hand -->

**Question:** What should manage our jobs? The router is the program that picks a machine, account and model for a new job. The dispatcher is the program that starts waiting jobs. Both run today, but the mod builders use their own small scheduler instead. None of the three watches a job after it starts, and that is where today's waste was. (Hard to read? Type STE, Binding or Both for a rewrite.) Which way do you want to go?
**Picked:** Watcher first, then the router (Recommended)
**Its description:** Why: fix today's real misses, then cut my hand starts. A small program checks every few minutes for long waits, empty queues and idle machines or accounts. After a week we use its record to decide what the router takes over. Cost: some hand starts go on until then. My pick: it closes the measured hole first.
**Other options:** Watcher only · Full router and dispatcher now · A second agent as dispatcher

## What the card said

<!-- answered 2026-12-25T23:54:08Z; recorded by `note` (OWNER); written by rimflow, never by hand -->

**Question:** What may the job watcher do without asking? This applies to whichever choice you make above. A long wait here means a builder sitting on a running game or a sleep, not real work. How far may it go?
**Picked:** Fix simple things, tell me the rest (Recommended)
**Its description:** Why: most waste has a safe fix. It ends a long wait but keeps the builder running, restarts a stopped queue, and wakes me for anything else. Gains: waste ends in minutes. Cost: now and then it cuts a wait that was useful. My pick: a cut wait is cheap to repeat.
**Other options:** Only wake the Conductor · Also stop and move whole jobs
