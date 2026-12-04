# Polish: ./publish's kept check tree (a record; nobody takes lines from it)

- The kept tree's own `.git/objects` keeps any object a check run wrote there (a `git fetch` inside the tree, as in bench's leftover of 2026-11-24); nothing prunes them. 2026-11-25.
- `scratch_clone.py` is not a pipeline file, so a change to `shed` does not run selftest_treecheck_kept at the door; making it one first needs its 6 could-not-look places and 8 unnamed budgets answered. 2026-11-25.
- A nested call before the fix of 46d2b57a56 left a 0-byte `rm-treecheck-kept.lock` inside the kept tree's `.git`; the reuse removes only the folders there, so that file stays. It is harmless. 2026-11-25.
- risk: the plant 'SIGTERM skips clean-up' of `selftest_treecheck_kept.py --mutants` ends the selftest itself with exit 143 and no FAIL line (measured on origin's publish.py too, 2026-12-03 7:21 PM PST), so the harness counts it NOT CAUGHT and the whole --mutants run reads RED: a real regression of the SIGTERM clean-up would hide in that standing red. Two other plants there no longer matched publish.py (fixed 2026-12-03).
