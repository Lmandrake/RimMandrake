# Waste read 320 (light): src/RimMandrake/rimflow/selftest_designer_stage_reads.py

- source sha256: `e0d46ddf8014c60432fa902f78dd3d50766ed51d100599fecb6412ccc76ac987`
- origin/main sha: `23000732409f90ead244321541147a2dfea91ef4`
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: grepped repo-wide for
  `selftest_designer_stage_reads` (imports, `src/RimMandrake/Utils/systemd/`, `infrastructure/*/`) — the
  only hits are its own self-references, the boundary-page JSON, pipeline_tests.d manifests (test
  listing, not a caller), and review-log/CSV mentions from a past Fable scan.

## Findings

- polish: `write()`, `check()` (defined at module scope) are shared verbatim across six sibling
  `selftest_*_reads.py` files (flagged in
  `infrastructure/agents/outside_review/bridge_code_review_2026-12-13/fable/tables/py_identical_functions.csv`
  row 39) — repeated work across files, not touched (out of scope for a light pass; no dead code here,
  all six test functions, `check`, `write`, and `HERE` are referenced).
- No dead import, function, parameter or constant found: every name in the file (six `t_*` tests,
  `check`, `write`, `HERE`, `TMP`, `FAILS`, `main`) is read somewhere in the same file.

## Tests

- Ran `python3 src/RimMandrake/rimflow/selftest_designer_stage_reads.py` before any edit: PASS (14/14
  ok, "PASS selftest_designer_stage_reads").
- No edit made, so no after-run needed.

## NOT READ

- The six sibling files sharing `write`/`check` (`selftest_conversion_owed.py`,
  `selftest_designer_old_rulings.py`, `selftest_maturation_dispatch_reads.py`,
  `selftest_maturation_reads.py`, `selftest_seat_restart_reads.py`) and `designer_stage.py` itself.
