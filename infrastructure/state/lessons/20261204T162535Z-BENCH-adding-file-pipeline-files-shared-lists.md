Adding a file to pipeline_files (shared_lists.py add-file) brings it under every lint that reads pipeline machinery (failure_counter_lint, could_not_look_lint, time_budget_lint), so old code in it can go red at once. Run those lints after an add-file, before landing: run_selftests.py went red on an old interop rerun counter the moment it was listed.

The other side (2026-12-11): a NEW file is outside those lints until add-file lists it, so a budget planted in a new file reads green. A lint test plants its fault in an already-listed file (publish.py) or lists the file first.
item: RIMMANDRAKE_BUILD_TEST_TIME_BUDGETS_DOOR_120_SECONDS_NIGHTLY_ONE_HOUR
home: skills/clone-landing-commits/SKILL.md
