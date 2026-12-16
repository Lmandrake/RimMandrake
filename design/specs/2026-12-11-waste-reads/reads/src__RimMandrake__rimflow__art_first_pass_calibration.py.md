# waste read: src/RimMandrake/rimflow/art_first_pass_calibration.py

- source sha256: 33689e61f4602647156fc93c730617c7a605e94da8a3899d66df0458065a1866
- origin/main sha: 1f3d0765425080fa6c9a1eac73f7385c9ff44b92
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: grepped repo-wide for
  "art_first_pass_calibration" and "art_eval_first_pass" across .py/.json/.service/.timer/.claude/settings.json —
  the only module-level caller is `selftest_art_first_pass_calibration.py` (a selftest, not recurring). The file's own
  docstring states it "runs only from `refusal_contract.py calibrate --model art_eval_first_pass`, never on a
  schedule," and `refusal_contract.calibrate` is invoked by name, not auto-scheduled for this family (no systemd
  unit/timer or maturation_dispatch LOOK_CAL_FAMILIES entry names `art_eval_first_pass`).

## Findings

- No dead code found: all four imports (`RC`, `C`, `P`, `R`) are used; every module-level function (`rows`, `spec_of`,
  `case_id`, `cases`, `planted`, `ask_opus`, `judge`, `run`, `main`) is used by `main`/`run` or by the selftest. No
  fix needed.
- Polish-only, not fixed: none noted.

## Tests

- `python3 src/RimMandrake/rimflow/selftest_art_first_pass_calibration.py`: PASS (19 cases), run once (no code
  change, so no before/after pair needed).

NOT READ: none beyond this file — the one assigned file was read in full.
