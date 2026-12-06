# Polish: refused start leaves no stage entry

- boundary.md DOES NOT SURVIVE: add `not handled:` for a stage_unopen or stage_abort call that raises in
  dispatcher.execute (each is in `try/except: pass`); the stage.json rows then stay and nothing says so.
- boundary.md DOES NOT SURVIVE: name a raise or StepCut after the stage_open commit and before `runs.append(run)` in
  dispatcher.execute; the slot is given back, the open run stays, and the next open charges it as `retry`.
- `src/RimMandrake/rimflow/designer_stage.py` `mod_prefixes`: it strips every non-alphanumeric from an alias, so no
  alias can name an id family spelled with an inner underscore. ColdStorage's 7 `COLD_STORAGE_*` build items and its
  live proof `COLD_STORAGE_PROOF_VERIFY_ROT_RATES_LIVE.txt` are therefore not required lines of stage 0's "What is
  already built". Only the title match lists them, as optional reading. risk: a Designer stage 0 on ColdStorage ends
  without an account of the cooling ladder (found 2026-12-05, `design/concepts/ColdStorage/version/readiness.md`).
  Fix: keep an alias's underscore form beside its stripped form.
