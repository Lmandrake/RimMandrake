# Later list: polish for the one control store (`design/specs/2026-11-29-one-control-store/boundary.md`)

One line per claim that failed test 1 (no ticket, no fix). Findings are numbered from the 2026-12-01 Work Desktop control store deep review (`infrastructure/agents/outside_review/control_store_review/00_review.md`).

- 5. `src/RimMandrake/rimflow/control_settings.py`: `_check_rules()` calls `setting()` for every setting in a cross-setting rule during `migrate(step)`, which would fail with `SettingMissing` if a future rule ever spanned two unmigrated steps (production RULES hold one rule per role, `role_models.<role>.valid`, whose two settings share the step `role-models`, so no rule spans two steps today). risk: skipping unmigrated rows during `import` could hide a malformed cross-step rule on a fresh migration unless `registry()` requires each rule's settings to share one migration step.
- Step 8 (`account-plan`) untouched-file polish: `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_control_settings.py.json`: `inputs` can list the account-plan module and CLI wrapper explicitly alongside the rimflow control modules.

