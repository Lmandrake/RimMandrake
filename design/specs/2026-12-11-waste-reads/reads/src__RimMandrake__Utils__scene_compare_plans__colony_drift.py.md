# Waste read: src/RimMandrake/Utils/scene_compare_plans/colony_drift.py

- source sha256: `508dc3fe38f72d99339c0f65c2c77e7f0bdf90c9e2631ef297747a89c292896e`
- origin/main sha at pull: `c2753db66ea37668dd000ab92fdc28aeea81a4e5`
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: checked
  `scene_compare.py`/`rand_trace.py` for a timer, hook, publish/landing/launch path or store
  loop — none found. The file is only loaded by `_load_plan()` in `scene_compare.py` on a
  human-issued CLI `compare --plan` run, and the sibling `colony_drift_rand.py` which `import`s
  nothing from it (it restates the same shape as its own module). `selftest_rand_trace.py` tests
  `rand_trace.py` itself, not a scheduled caller of this plan file; `selftest_scene_compare.py`
  does not reference it either. Not a recurring caller.

## Findings

- No dead code found: every module-level name (`SAVE`, `LIMIT`, `CALM`, `CAST`) is read by
  `scene_compare.py`'s `_load_plan`/`run_live`, and `plan(c)` is the one entry point the loader
  calls. No unused import, function, parameter or constant.
- No polish items.

## Tests

- Loaded the module directly via `importlib.util` and called `plan(FakeC())`: returns the
  expected `dict(until=1200, record=[...8 tuples...])`. No change made, so no before/after diff.

NOT READ: nothing else in this file; it is 13 lines and fully read above.
