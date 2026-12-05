# Work bundle WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261205-224757

## Group 1: one cause, both members

- Members: `RIMMANDRAKE_FIX_TIP_CHECK_RED_6E077490` (selftest_lane_sweep.py red),
  `RIMMANDRAKE_FIX_TIP_CHECK_RED_29EC5267` (selftest_control_settings.py red).
- Class: REAL. The scene was wrong, not the guard. Commit dea0b5bf2cd8 (direct line B) made
  `list_shape.filer_owns` hold a ticket that the Conductor window claimed (seat BENCH, no role_unit on the claim).
  The sweep simulation in `src/RimMandrake/rimflow/lane_sweep.py` seeds every ticket with a claim from seat BENCH
  and no role_unit, so the lane held every seeded ticket and each regime read `no_ender` or found nothing.
- Red run: both tests red on origin/main 0cf98c51b4 (logs `/mnt/d/ClaudeWork/scratch/tipred/lane.log`, `ctl.log`).
- Fix: the seed claim carries a run's unit (`FILER_UNIT`, or the filing run's unit). Green: lane_sweep ALL PASS
  (32 s), control_settings 30 promises passed (91 s) (`laneB.log`, `ctlB.log`).
- Homes: both `pipeline:lane-bundle-sweep`. Shapes: one cmd check each, the test file itself.
