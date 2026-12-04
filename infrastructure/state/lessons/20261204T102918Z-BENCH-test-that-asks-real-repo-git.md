A test that asks the real repo `git log -1 origin/main -- <path>` (or any path-limited log) for a fixture path that never existed walks the whole history before it answers empty: about 10 s a call here. Give the case its answer (patch the reader) or ask a fixture repo. Seen in selftest_new_machinery_review.py, 8 calls, 83 s of an 84 s run.
item: RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED
home: skills/git-efficiency
