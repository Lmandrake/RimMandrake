# Light waste read: selftest_seal_steward_section.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 330.
Light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: grepped the whole repo
(`.py`, `.sh`, `.json`, `.yaml`, `.yml`, `.service`, `.timer`) and `src/RimMandrake/Utils/systemd/` and
`infrastructure/*/` for `selftest_seal_steward_section` — every hit is either this file itself, the
boundary-page/pipeline-test registration entries, a bundle/ledger/code-review record of its earlier fix, or
a `design/specs/2026-12-11-tests-earn-their-place/inputs/*.json` list. Nothing imports it or calls it as a
function. It is a standalone offline selftest, run only as its own `python3 <file>` invocation (registered
in `src/RimMandrake/Utils/pipeline_tests.d/`), not by a timer, landing step or launch.

Already code-reviewed CLEAN at this exact content: `infrastructure/state/code_review/BENCH.jsonl`
records `sha256 79fc8fa0bf...` verdict `clean` (2026-12-05), after an earlier OUTSIDE_REVIEWER flag
("Removed the SM.isolate temp directory on exit") was fixed and unflagged the same day. Source SHA256
today matches that clean verdict exactly: `79fc8fa0bf4925301c77a235de8b8b132a00e40a293c66e29a449c1d06bd0629`.
origin/main `62d5eef1dafce333e1029344237686ae40711cad` (= HEAD; no pull was needed).

Read the whole file (136 lines).

## Findings

- **Dead code: none found.** Every import (`json`, `os`, `shutil`, `sys`, `tempfile`,
  `selftest_maturation` as `SM`) is used. Module-level names `M`, `FAILS`, `MOD`, `DECISION`, `PREAMBLE`,
  `SEALED_HEADING`, `W` are each read by at least one `check`/`t_*`/`setup`/`launched`/`main` function. All
  four `t_*` functions are called from `main()` and exercised.
- Everything else (growth, two deciders, stale requirements) is out of scope for a light pass; nothing in
  the single read suggested a named finding worth writing down as polish.

No code changed.

## Tests

Before and after (no change): `python3 src/RimMandrake/rimflow/selftest_seal_steward_section.py` rc=0,
`RESULT: PASS (0 check(s) failed)` both times (ran once; file untouched).

## NOT READ

`selftest_maturation.py` (its fixture module, `SM`) was read only at the call sites this file exercises
(`SM.M`, `SM.copy_blind`, `SM.FAKE_DH`, `SM.BLIND_CLOCK`, `SM.ITEM`, `SM.isolate`, `SM.restore`), not as a
whole file. No live/bridge check was run (file is offline-only on temp roots by design).
