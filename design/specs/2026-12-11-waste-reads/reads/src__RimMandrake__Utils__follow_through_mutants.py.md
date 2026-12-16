# waste read 310 (light): src/RimMandrake/Utils/follow_through_mutants.py

- source sha256: f5c9a2e2ca5a04f8ffe3b4491047fc7331442d3de4ee5ab4339e96d220bb9e7a
- origin/main sha at read time: f7095ea9033cd94c6df1a4358071acbd6dadafe1
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: grepped the whole repo
  (including `src/RimMandrake/Utils/systemd/*` and `infrastructure/*/`) for `follow_through_mutants`; the
  only hits are the file's own docstring/usage line, a polish note in
  `design/specs/2026-11-23-follow-through-audit/polish.md`, and historical ledger/code_review log lines.
  `rm-follow-through.service` calls `follow_through.py tick --apply` directly, never this mutant harness.
  Not named in any `.service`/`.timer` file or any other Python module's imports.

## Findings

- No dead code found. All five imports (`os`, `shutil`, `subprocess`, `sys`, `tempfile`) are used; both
  functions (`run_checks`, `main`) are called; `HANG_S`, `SRC`, `CHECKS`, `MUTANTS`, `RUNNER` are all read.
  Nothing to fix.

## Tests

- Ran `python3 -I src/RimMandrake/Utils/follow_through_mutants.py` before touching anything (no change was
  made, so no after-run was needed): control green on both checks, 24 of 24 mutants caught, exit 0.

## NOT READ

- `follow_through.py` itself, `selftest_follow_through.py`, and
  `src/RimMandrake/rimflow/acceptance/step5_follow_through_accept.py` (the checks this harness drives) were
  not read line-by-line; this pass covers only `follow_through_mutants.py`.
