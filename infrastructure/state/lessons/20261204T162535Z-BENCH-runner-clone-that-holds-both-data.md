A runner clone that holds both data and the code that timers run cannot be pinned to an older commit as a whole: the tick reads its own ledger shards from it and would forget acts it already landed. Pin only the code: overlay the older commit's .py/.sh bytes on the working tree after each sync and give them back before the next (verified_pointer.py). Every reader of 'local edits' in that clone (ops_clocks deploy_dirty, ops_watch rerun_tree_dirty) must then tell overlay bytes from a hand edit.

Reading the overlay from the live side: a fixer that checks whether its pipeline fix runs on Archmagi reads 'verified_pointer.py show' first; the fix runs only once the pointer holds its commit (2026-12-08: the outside-review lander beat at 08:27 PST ran the old rule; the pointer moved at 08:40 and the 08:42 beat landed 78 reports).
item: RIMMANDRAKE_BUILD_TEST_TIME_BUDGETS_DOOR_120_SECONDS_NIGHTLY_ONE_HOUR
home: design/specs/2026-12-04-test-time-budgets/boundary.md
