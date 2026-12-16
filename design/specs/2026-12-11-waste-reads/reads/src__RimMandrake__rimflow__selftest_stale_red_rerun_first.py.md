# Waste read 342 (light): src/RimMandrake/rimflow/selftest_stale_red_rerun_first.py

- source sha256: f855f516d5ee4ffa972de73ad4d9ed0cb5cdfa65eb4a86c852fa23014627da6c
- origin/main sha (at pull): dfd65a6dce0864b9b09bb4b6e35fd3f3d7137dd9
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: repo-wide grep for `selftest_stale_red_rerun_first` outside the file itself turns up only: its boundary page (`design/specs/2026-11-23-stale-red-rerun-first/boundary.md`), the closed item that names it as an acceptance test (`infrastructure/state/items/closed/RIMMANDRAKE_RERUN_STALE_RED_DECIDER_BEFORE_ANY_BUILDER_RUNS.md`), its two `pipeline_tests.d` registration JSONs (test row + pipeline_files glob), an archived sampler/evidence snapshot, and the waste-reads queue entry. No hit in `src/RimMandrake/Utils/systemd`, any `infrastructure/*/` code, or `.claude/settings.json` hooks. It is driven only through `pipeline_tests.d` at `./publish`'s delta-selected door checks (run when a changed path matches its declared `inputs` glob, `design/specs/2026-11-23-stale-red-rerun-first/boundary.md`) and `run_selftests.py --only`, not imported as a module by any other code.

## Findings

- No dead code. Checked by AST: all 7 imports (`hashlib`, `json`, `os`, `shutil`, `sys`, `tempfile`, `maturation_dispatch as MD`) are used. All module-level names (`MOD`, `NOW`, `CFG`, `STALE_RED`) and both helpers (`row`, `cert`) are referenced within the file. No unused parameters or constants found.
- Polish (not fixed, per light-pass scope): none found beyond ordinary style; nothing flagged.

## Tests

- Ran before and after (no change made): `python3 src/RimMandrake/rimflow/selftest_stale_red_rerun_first.py` → ALL PASS (4 of 4).

## NOT READ

- `src/RimMandrake/rimflow/maturation_dispatch.py` (the module this selftest exercises, `MD.red_deciders`/`MD.stale_key`/`MD.cert_red_decide`/`MD.cert_rerun_decide`) — out of scope for this ticket's one file.
