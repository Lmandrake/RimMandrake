A ./publish that changes a pipeline file runs about 12 min of door tests (165 tests, 712 s on 2026-11-28). A Bash call that the harness moves to the background is killed at 10 min, and the publish dies before its push. Run every ./publish of a pipeline file under waitalive.py run in the foreground.
item: RIMMANDRAKE_READ_FIX_C06651542E_WITH_FRESH_EYES
