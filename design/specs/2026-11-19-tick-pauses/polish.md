# Polish beside design/specs/2026-11-19-tick-pauses/boundary.md

## (fresh read, WB-pipeline-read-rimflow-20261128-092425, 2026-11-28)

- `src/RimMandrake/rimflow/maturation_autonomy.py` unblock_key has no `<version>|` prefix, unlike the page's block-on-closed-items-lifts-once text, and selftest_tick_pauses.py checks the key against MA.unblock_key itself; fix the page text or the key.
- `src/RimMandrake/rimflow/maturation_autonomy.py` _book_live_runs: a run store that cannot be read becomes runs=[] and books nothing without saying UNMEASURED (the clone guard still refuses a second run).
