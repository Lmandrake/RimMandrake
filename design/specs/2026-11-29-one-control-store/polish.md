# Later list: polish for the one control store (`design/specs/2026-11-29-one-control-store/boundary.md`)

One line per claim that failed test 1 (no ticket, no fix). Findings are numbered from the 2026-12-01 Work Desktop control store deep review (`infrastructure/agents/outside_review/control_store_review/00_review.md`).

- 5. `src/RimMandrake/rimflow/control_settings.py`: `_check_rules()` calls `setting()` for every setting in a cross-setting rule during `migrate(step)`, which would fail with `SettingMissing` if a future rule ever spanned two unmigrated steps (`RULES = {}` in production and all eight migration steps are complete). risk: skipping unmigrated rows during `import` could hide a malformed cross-step rule on a fresh migration unless `registry()` requires each rule's settings to share one migration step.
- Step 8 (`account-plan`) untouched-file polish: `src/RimMandrake/Utils/account_plan.seed.json:2`: `_doc` still describes `plan_in_force` falling back to `account_plan.seed.json` (seed is now used only by `./acct init`).
- Step 8 (`account-plan`) untouched-file polish: `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_control_settings.py.json`: `inputs` can list the account-plan module and CLI wrapper explicitly alongside the rimflow control modules.

- Untouched-file polish: `src/RimMandrake/rimflow/control_snapshot.py:223` comment still says `SEND_DEADLINE_S = 30s` (and `design/specs/2026-11-29-one-control-store/boundary.md:253` says `30 s`), whereas line 42 sets `SEND_DEADLINE_S = 300`.
