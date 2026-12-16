# waste read 308 (light): control_acts_export_breaks_accept.py

- source sha256: `920749625ec67c639d6432cd86cc569aa261ac5c8251da30dd419e23c91fe70e`
- origin/main sha: `8b50db498ba4aa2d4fe1ba4e58e0180c61057710`
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: grepped for
  `control_acts_export_breaks_accept` and for `import control_acts_export_breaks_accept` /
  `from control_acts_export_breaks_accept` across the whole repo (code, systemd units,
  `infrastructure/*/`, `pipeline_tests.d/`). Only two live callers exist and both are
  non-recurring per-change tools: the pipeline test registry
  (`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.acceptance.control_acts_export_breaks_accept.py.json`,
  run only when its declared inputs — the file itself and the boundary page — change) and
  the boundary page's own prose pointer
  (`design/specs/2026-11-19-control-acts-export/boundary.md:9`). No timer, launch script
  or systemd unit names it.

## Findings

- No dead code: every import (`os`, `shutil`, `subprocess`, `sys`, `tempfile`,
  `boundary_check as B`, `settings_source.SETTINGS`), every function
  (`run_test`, `main`, nested `skip`), and every `BREAKS` entry is read by the file's own
  control flow (`names = B.promises(PAGE)` against `BREAKS`, then one break+run per name).
  No unused parameter or constant found by inspection (no pyflakes available in this
  environment; checked by hand instead).
- Polish, not fixed: inside `main()` the outer loop variable `src` (line 93,
  `src = os.path.join(REPO, "src", "RimMandrake")`) is shadowed and overwritten in the
  second loop (line 120, `src = orig`) for an unrelated purpose (the file text being
  patched). Harmless — the first `src` is only used before the second loop starts — but
  a single rename of one of the two would remove the confusing reuse. Not touched: this
  is a clarity nit, not dead code, and this pass only fixes clear dead code.

## Tests

- Already-known-clean (per `infrastructure/agents/outside_reviewer_log.md`, two prior full
  reads 2026-12-05 marking the file clean) — not treated as SETTLED-ALREADY here because
  neither prior record is itself a `reads/` report or a `code_review_status.py` CLEAN entry
  for this exact file after 2026-12-11 (checked: `code_review_status.py check` on this path
  reports `NO PAGE`, and `design/specs/2026-12-11-waste-reads/reads/` had no file for this
  path before this one).
- Ran `python3 src/RimMandrake/rimflow/acceptance/control_acts_export_breaks_accept.py`
  directly (this *is* the file's own selftest/acceptance check — no separate
  `selftest_*.py` exists for it): PASS, 11 of 11 breaks rejected by their named test.
- No code change made, so no before/after diff to re-run; the single PASS above stands as
  both readings.

NOT READ: `selftest_control_acts_export.py` and `control_acts_export.py` (the system under
test) — out of scope for this file's light pass.
