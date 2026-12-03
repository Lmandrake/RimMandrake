# Polish for the owner message door

One line per claim, beside `boundary.md`. The next Work Bundle that changes a named file takes its line and removes it.

- `src/RimMandrake/rimflow/owner_door.py` (`say`, `shown_text`): a line written by a run reads as his words. risk: `./door
  "<words>"` with no `--who` records `who=OWNER` from any shell, a run with `RM_ROLE_UNIT` set included, and the ledger
  pass then writes those words as `--owner-said`; a helper that uses the door to reach the Conductor would put its own
  words on the ledger as his. The head `HIS WORDS THROUGH THE DOOR ... answer him or act on them first` also stands
  over a line whose `who` is not OWNER (seen live 2026-12-03, lines `20261203-195855-72ddbe` and
  `20261203-200440-751a3c`, both written with `--who BENCH` by the door's builder; neither was ledgered). The change:
  `say` refuses or renames `who=OWNER` when `RM_ROLE_UNIT` is set, and the shown text heads a line that is not OWNER's
  as a run's line, after his lines. Red case first: a `say` with `RM_ROLE_UNIT` set and no `--who` ends as an OWNER line.
