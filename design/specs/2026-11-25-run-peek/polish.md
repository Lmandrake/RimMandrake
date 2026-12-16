# Polish: run peek

- `src/RimMandrake/rimflow/run_peek.py` `PROGRESS` regex: a note whose text holds an escaped quote (`\"` in the shell
  command) is cut at that quote, so `show` prints a shortened last PROGRESS note. Display only; no count changes.
- `design/specs/2026-11-25-run-peek/boundary.md`: header cites `src/RimMandrake/rimflow/roles/conductor.md` §Start of turn for `run_peek.py show`, which moved to `src/RimMandrake/rimflow/roles/conductor_cards/diagnosis.md` §Peek and measure.
