# Polish: the fast add lane

One line per finding that is not a Problem against `boundary.md` beside this file (the code review rule,
`src/RimMandrake/rimflow/roles/code_review.md`). No line is a ticket. The next Work Bundle that changes the named file does
the line and removes it. First written by the blind review RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_94E6C938CA_BLIND.

- `src/RimMandrake/rimflow/fast_add.py` `parts()`, the "MISSING offline" line: it says "run its command, or `fast_add.py
  status <ID> --run`". A command run by hand writes no `runs_today` stamp, so `status` without `--run` still reads not
  done. The stamp writer is `maturation.py certificate <Mod> --run`; name it in place of "run its command".
  `src/RimMandrake/rimflow/roles/fast_add.md` step 8 also names no stamp writer. risk: the ticket's outcome check is
  `status <ID>` without `--run`, so it stays red after the worker reads done with `--run`, and a worker that runs the
  command by hand reads not done again.
- `src/RimMandrake/rimflow/fast_add.py` `brief_ctx()`, the Conductor's own act (`open --why`, no `--owner-said`): `{SOURCE}`
  becomes "the Conductor's act (RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS)". `maturation.py lock-bars --source`
  accepts only `OWNER:<tsn>`; for this act that is the tsn of the ticket's file event, as in the owner's case. No call site
  or doc outside the module docstring uses `open --why` today.
- `src/RimMandrake/rimflow/fast_add.py` `file_argv()`: the title says "fast add by his word" also for the Conductor's own
  act.
- `src/RimMandrake/rimflow/fast_add.py` `word_of()`: "at your walk as station N" outranks the other parts. A recorded
  station with a red or stale offline row reads "at your walk" on the Maturation page.
- `design/specs/2026-11-28-fast-add-lane/boundary.md`: the command synopsis does not show the `open --why "<the
  Conductor's reason>"` form, which the code accepts and its docstring documents.
- `src/RimMandrake/rimflow/roles/fast_add.md`: line 14 heading `## the user's words, {SAID_AT}` has a lowercase `the`,
  and line 4 cites `CLAUDE.md` `§The Conductor speaks with the owner's authority` (now `user's`).
