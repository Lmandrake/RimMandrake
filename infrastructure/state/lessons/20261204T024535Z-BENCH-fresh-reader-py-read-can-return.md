fresh_reader.py read can return TEST GAP decisions without writing the tests: on 2026-12-03 the read of 0a1f932567 sealed three TEST GAPs and its repair step only withdrew a FIX. The fixing run must read the sealed decisions file (fresh_reads/<sha>/*.json), not stop at 'Fresh read complete', and write a gap in its own change's test itself (planted red, real green).

Also: fresh_reader.py read prints only 'Fresh read complete' when it skipped a FLAGGED code file; the sealed JSON then has no decision for that file. Check the decisions keys (or fresh_reader.py holds) before you report the code as read.
item: RIMMANDRAKE_CONTINUE_BUILDER_PAST_THREE_RESTARTS_WHEN_EACH_MADE_PROGRESS
home: design/specs/2026-12-01-fresh-read-beside-run/boundary.md
