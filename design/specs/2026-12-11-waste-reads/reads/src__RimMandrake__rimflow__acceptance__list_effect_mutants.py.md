# Waste read 333 (light): src/RimMandrake/rimflow/acceptance/list_effect_mutants.py

- source sha256: `6f9fb1700e50b23ca88ec6e9725610ccb4061548e92a8afd8490601ba5d75b3f`
- origin/main sha: `3eff8dbb9330d5013bbd51d39f027bb7797aff5e`
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: checked
  the five `pipeline_tests.d/tests/*.json` rows (only `selftest_list_effect.py.json`
  names the mutant's target test, nothing names this script itself), the one
  `pipeline_files/rimflow.acceptance.list_effect_mutants.py.json` row (a glob that
  triggers OTHER tests when this file changes, not a caller of it), `publish.py`,
  `nightly_scope.py`, `.claude/settings.json`, `src/RimMandrake/Utils/systemd/`, and a
  repo-wide grep for the filename: the only other hit is its own docstring/`sys.argv[0]`
  use inside itself. No selftest or acceptance script imports it either. It is a
  hand-run mutation-testing script (proves `selftest_list_effect.py` catches planted
  faults in `list_effect.py`), not a recurring caller.
- findings: none. All 5 imports (`hashlib`, `os`, `shutil`, `subprocess`, `sys`) are
  used; `run_test()`'s three return values are all consumed by its two call sites.
  No unused function, parameter, or constant found by repo-wide grep. Nothing to fix.
- tests: ran the file itself (`python3 list_effect_mutants.py`) once, before only (no
  code change, so no after-run needed): control green, 16 of 16 mutants caught,
  `list_effect.py` restored byte-identical, exit 0.
- NOT READ: no deeper review beyond the waste/dead-code scope of this light pass.
