maturation.py is over 7,000 lines and a new module-level def silently replaces an older one of the same name: a new _git_show(rev, path) overrode lock_bars' _git_show(root, commit, path), and only selftest_lock_commit_is_landed at ./publish caught it. Grep the module for 'def <name>(' before adding a helper there.
item: RIMMANDRAKE_TRIM_BLIND_CHALLENGE_ONE_ROUND_NEW_TESTS_ONLY
home: NONE
