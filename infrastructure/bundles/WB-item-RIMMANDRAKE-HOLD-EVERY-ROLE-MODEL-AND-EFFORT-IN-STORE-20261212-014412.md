# WB-item-RIMMANDRAKE-HOLD-EVERY-ROLE-MODEL-AND-EFFORT-IN-STORE-20261212-014412

System: item RIMMANDRAKE_HOLD_EVERY_ROLE_MODEL_AND_EFFORT_IN_STORE. Worker: detached BENCH run on SteveDesktop, 2026-12-11.

| member | class | outcome | ledger |
|---|---|---|---|
| RIMMANDRAKE_HOLD_EVERY_ROLE_MODEL_AND_EFFORT_IN_STORE | FIXED | every role's model and effort in the control store; landed 747db74263, aa4c1873c3; fresh-read repair 29e8d19683; polish 477c847bf8; live store migrated (act ct_000955) | claim 6bda4633bd, notes dee2091430 and 9bc4ecdfca, close (this run) |
| RIMMANDRAKE_REPAIR_GAME_HOLD_REFUSES_LOOK_RED_SINCE_LANDING | FIXED (found in this run) | selftest_judge_beside_despite_hold pins RM_HOST=archmagi, 33f85051ea; fresh-read repair cd90226d0c | file refused as done in this run at 33f85051ea |

Evidence:
- Acceptance test `python3 src/RimMandrake/Utils/selftest_role_models_from_store.py`: 8 promises green on origin/main. It failed 8 of 8 on base c5a54c00b4, where the standing check `role_models.py check` named 23 second copies.
- The 160 registered pipeline tests of the touched files: green after two repairs (gemini_worker and selftest_control_settings).
- 80 further importer tests: 73 green. Four were red because this clone's sparse checkout has no test images. One was red before this change, on SteveDesktop only, and is fixed in 33f85051ea.
- Fresh reads sealed: `/mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/aa4c1873c306a12e132248e7f322d128dc156465` and `/mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/33f85051eac5a79826c99e4c438ada1d389db1fd`.

Polish:
- Done:
  - The work-desktop-gemini-worker page now gives the door timeout as 70 s.
  - The look-judge calibration test lists its two missing inputs.
  - The one-control-store polish line no longer says `RULES = {}` in production, which was false.
- Left for the next bundle that touches the file, each still true and larger than a polish edit:
  - maturation.py
  - maturation_autonomy.py
  - fast_add.py
  - list_dispatch.py
  - control.py
  - set_down_judge.py (a Codex rollout reader)

State: all members have an outcome. Bundle done.
