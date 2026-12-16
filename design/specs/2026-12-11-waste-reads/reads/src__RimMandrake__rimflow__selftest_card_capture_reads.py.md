# Waste read 354 (light): src/RimMandrake/rimflow/selftest_card_capture_reads.py

- source sha256: `010cd3af4c9b720fbb5888d44eb4188bb2fda7af4a234b704fd594450262615f`
- origin/main sha: `4c39b70290ba6768ec79e04a7237c8cb38691be6`
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: grepped repo-wide for
  `selftest_card_capture_reads` (imports, `src/RimMandrake/Utils/systemd/`, `infrastructure/*/`, `.claude/settings.json`) —
  hits are its own self-reference, the boundary page (`design/specs/2026-11-19-card-capture-reads/boundary.md`),
  the `pipeline_tests.d` manifests (test listing, not a caller), the `nightly.json` test-run manifest, a judge
  verdicts record, and three clean `OUTSIDE_REVIEWER.jsonl` entries (2026-12-02/2026-12-05). No timer/service/
  hook/publish-path caller; `./publish` runs it as a listed test, not a program that imports it.

## Findings

- No dead import, function, parameter or constant found: `os`, `sys`, `time` are all read; both `t_*` tests,
  `check`, `main`, `HERE` and `FAILS` are all read in the same file.
- `check`/`main` structure is shared (not verbatim-identical) with sibling `selftest_*_reads.py` files —
  noted, not touched (out of scope for a light pass; no identical-function flag found for this file in
  `infrastructure/agents/outside_review/bridge_code_review_2026-12-13/fable/tables/py_identical_functions.csv`).

## Tests

- Ran `python3 src/RimMandrake/rimflow/selftest_card_capture_reads.py` before any edit: PASS (6/6 ok,
  "PASS selftest_card_capture_reads").
- No edit made, so no after-run needed.

## NOT READ

- `card_capture.py` itself (whole-file waste read already filed at queue position 73,
  `reads/src__RimMandrake__rimflow__card_capture.py.md`).
- The sibling `selftest_*_reads.py` files sharing structure.
