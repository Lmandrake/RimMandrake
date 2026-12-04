# RIMMANDRAKE_BUILD_TEST_TIME_BUDGETS_DOOR_120_SECONDS_NIGHTLY_ONE_HOUR

## What the card said

<!-- answered 2026-12-04T14:49:05Z; recorded by `note` (OWNER); written by rimflow, never by hand -->

**Question:** You ruled a 120 second check budget at the publish door (the step that puts a commit on main). Checks that do not fit run after landing, on the tip check (a timer that tests the newest main and offers a revert on a red). Open point: pipeline code (the launchers, the tick, the spend tools) can break every run if a bad change lands. The guard on offer is a 'last verified' pointer: runs start from the last commit the tip check passed, not from the newest. That pointer is not built yet. (Hard to read? Type STE, Binding or Both for a rewrite.) How should pipeline code land?
**Picked:** Land first, pointer guards (Recommended)
**Its description:** Why: one rule for every file, and no publish ever waits. Buys: the simplest door. Costs: the pointer must be built first, and a bad change sits on main until the tip check reads it. Recommended because the pointer removes the one real danger and the review found half of door time went to checks that never failed.
**Other options:** Small fixed set for risky files · Land first now, pointer later · Measure first, decide after
