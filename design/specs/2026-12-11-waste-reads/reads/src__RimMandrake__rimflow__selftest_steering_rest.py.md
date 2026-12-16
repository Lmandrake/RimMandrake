# waste read 313: src/RimMandrake/rimflow/selftest_steering_rest.py

- source sha256: `6ba37a264bc53ba7fd9e3b604c9f6ad67b378fb62d2a6115c8c37cf8aa5c783c` (148 lines; the same bytes the outside reviewer marked clean on 2026-12-08 at `54f4a140b23`)
- origin/main sha read at: `a0b4386c4213696120f9169a4f384548930f4b1e`
- full read (the light pass stopped on the named caller). The caller is not a recurring path: `selftest_steering_numbers.py:t_store_change_reaches_next_call` imports `SteeringRest` into its own unittest suite. That file is itself a selftest, and it runs only at `./publish` when one of its declared inputs changes (`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_steering_numbers.py.json`). `grep -rn selftest_steering_rest` finds no timer, hook, door or loop caller in `src/RimMandrake/Utils/systemd` or `infrastructure/*/`. The other hits are docs (boundary, inventory), the pipeline_tests glob, and ledger and code-review records.
- So every finding is polish.

## Findings

- **Wall time (measured, polish):** `/usr/bin/time -p python3 selftest_steering_rest.py` 3 runs: real 1.32 / 1.37 / 0.84 s (user 0.27–0.33 s); `Ran 19 tests in 0.599s`. Each test builds one temp sqlite control store (`C.init()` per setUp, 19 inits). That cost is per selftest run only, so this is not waste worth a touch.
- **Dead code (measured):** an AST name-use check finds 0 unused imports among 14 bound names. Every helper (`set`, `cycle_route`, `policy_test`) has callers.
- **Plumbing-only tests (polish, already filed):** the generated `test_testing_*` methods (`policy_test`) prove only that a `testing.*` store setting reaches `TP.param`, not that a program decides from it. The lesson `infrastructure/state/lessons/20261212T032455Z-BENCH-selftest-that-loops-over-every-declared.md` records this, and `selftest_store_keys_have_readers.py` covers the gap. No new action.
- **Two deciders / gone requirement / unbounded growth:** none found. The temp store is removed by `addCleanup`. The test count follows `S.DECLARATIONS` (19 tests now, against the 23 the 2026-12-08 review counted). This is expected, because the count tracks the declarations.

## Tests

- before: `python3 selftest_steering_rest.py`: 19 tests OK (rc 0, 3 runs).
- after: no code change, so no after-run and no fresh read.

## NOT READ

- Nothing in this file was skipped. I did not re-read the modules it imports (`control_settings`, `testing_policy`, `list_dispatch`, `dispatcher`, `kind_bundles`, `maturation_autonomy`, `pipeline_control`, `owner_interaction`, `machine_line`, `control_snapshot`); each has its own queue entry.
