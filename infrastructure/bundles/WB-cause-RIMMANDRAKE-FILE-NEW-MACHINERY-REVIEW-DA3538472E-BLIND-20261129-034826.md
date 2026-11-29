# Work bundle WB-cause-RIMMANDRAKE-FILE-NEW-MACHINERY-REVIEW-DA3538472E-BLIND-20261129-034826

Group 1 (the one member): `RIMMANDRAKE_SWEEP_DEAD_RUN_CLONES_FINISH_NEVER_RAN`, class REAL.
- Fix `28d22cc4b1`: `detached_helper.return_all` finishes a dead run (record launching/running, unit dead, started 1 h+
  ago) with `detached_helper.py finish --unit`, then returns its clone; SteveDesktop clock
  `infrastructure/stevedesktop/clone_return/`. Polish `7cf6f963aa` (unit mode 644, polish.md line done).
- Test `selftest_detached_reap.py::a-run-whose-finish-never-ran-is-swept`: red at base, green on the fix.
- Live: SteveDesktop clock installed; first run returned the 31 h stranded clone (bundle under
  `~/rm/runs/store/orphans/bundles/20261129T051502Z-...`). Archmagi run exit 0, nothing to sweep.
- Blind review of the new machinery filed: `RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_7CF6F963AA_BLIND`.
- Close waits for the Archmagi timer's first firing after the commit (10:15 PM PST 2026-11-28): the --live check.
Next: close the member with `--live "unit=rm-clone-return.timer max_age=3h"`.
