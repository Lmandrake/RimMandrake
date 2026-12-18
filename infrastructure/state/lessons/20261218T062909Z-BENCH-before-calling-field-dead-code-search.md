Before calling a field dead code, search the whole repo with no output cap: in the 2026-12-17 quiet scan, 'git grep BurnHistory | head' showed only ten conversation hits and hid KernelTests.cs:377, the lineage test that reads it; the deletion was reverted before landing. Count hits per path (git grep -c) instead of truncating.
item: RIMMANDRAKE_RESTART_QUIET_FILE_SCAN_3580_NEVER_READ
home: skills/confident-wrong-numbers
