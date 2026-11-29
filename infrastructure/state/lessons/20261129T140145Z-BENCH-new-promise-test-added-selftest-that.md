A new promise test added to a selftest that has a --mutants harness runs under every older plant too: a wait on a child process that one plant makes endless (the dead-holder plant of selftest_treecheck_slots.py) holds the whole mutant run at the call deadline, silent. Give each such wait its own hang guard that reads as a red, as the older tests do.
item: RIMMANDRAKE_BOUND_PUBLISH_CHECKS_ACROSS_RUNS_LOAD_NEAR_FIFTY
home: skills/mutate-your-checker
