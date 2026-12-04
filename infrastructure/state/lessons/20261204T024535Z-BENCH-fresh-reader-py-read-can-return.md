fresh_reader.py read can return TEST GAP decisions without writing the tests: on 2026-12-03 the read of 0a1f932567 sealed three TEST GAPs and its repair step only withdrew a FIX. The fixing run must read the sealed decisions file (fresh_reads/<sha>/*.json), not stop at 'Fresh read complete', and write a gap in its own change's test itself (planted red, real green).
item: RIMMANDRAKE_CONTINUE_BUILDER_PAST_THREE_RESTARTS_WHEN_EACH_MADE_PROGRESS
home: design/specs/2026-12-01-fresh-read-beside-run/boundary.md
