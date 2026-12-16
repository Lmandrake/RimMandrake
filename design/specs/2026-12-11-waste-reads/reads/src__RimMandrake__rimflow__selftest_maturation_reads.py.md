# Waste read 347 (light): src/RimMandrake/rimflow/selftest_maturation_reads.py

- source sha256: `75c8caceb9fc5591980cd26b7fc5815504d72f69e44298977abb85c4ccf88b98`
- origin/main sha: `259f2ecf916c687515fa0b33c4fb02816a2a9a1e`
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: grepped repo-wide for
  `selftest_maturation_reads` (imports, `src/RimMandrake/Utils/systemd/`, `infrastructure/*/`) — hits are
  its own self-references, the boundary-page JSON
  (`src/RimMandrake/Utils/boundary_pages.d/2026-11-19-maturation-reads.boundary.md.json`), the
  pipeline_tests.d manifests (test listing, not a caller), `door_tests.json`/`nightly.json` test-run
  manifests, an ignition-premortem doc, and a sibling waste-read report naming it as NOT READ. No
  timer/service/hook/publish-path caller.

## Findings

- polish: `write()`, `check()` (module scope) are shared verbatim across six sibling `selftest_*_reads.py`
  files (flagged in
  `infrastructure/agents/outside_review/bridge_code_review_2026-12-13/fable/tables/py_identical_functions.csv`
  row 39) — repeated work across files, not touched (out of scope for a light pass; this file is not the
  original either).
- No dead import, function, parameter or constant found: every name (three `t_*` tests, `check`, `write`,
  `HERE`, `TMP`, `FAILS`, `main`, `M`) is read in the same file.

## Tests

- Ran `python3 src/RimMandrake/rimflow/selftest_maturation_reads.py` before any edit: PASS (7/7 ok,
  "PASS selftest_maturation_reads").
- No edit made, so no after-run needed.

## NOT READ

- The sibling files sharing `write`/`check` (`selftest_conversion_owed.py`,
  `selftest_designer_old_rulings.py`, `selftest_maturation_dispatch_reads.py`,
  `selftest_designer_stage_reads.py`, `selftest_seat_restart_reads.py`) and `maturation.py` itself.
