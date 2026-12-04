# WB-cause-RIMMANDRAKE-FIX-GIMMESOMESLACK-GROUND-CORDS-FLAT-ON-ONE-SEVEN-20261204-145450

Worker: detached BENCH run, clone RIMMANDRAKE_REDRAW_POWER_POLE_BASES_AS_REAL_MOUNTINGS_ALL_STYLES.det. Started 2026-12-04.

## Members and class (step 1)

- RIMMANDRAKE_REDRAW_POWER_POLE_BASES_AS_REAL_MOUNTINGS_ALL_STYLES: REAL (art, his order). Pictures that end in a cut
  pole: Scrapper AerialMast, Scrapper AerialLampMast, Modern AerialMast. Already a mounting (left as is): Industrial both
  (gusseted base plate), Modern AerialLampMast (gusseted bolt collar, the reference of intent), Futuristic both
  (buttressed plinth), the unstyled default AerialMast and AerialLampMast (dirt mound). Overview:
  /mnt/d/ClaudeWork/scratch/polebase/all_masts_before.png. No pole picture carries a keep mark (art.py status).
- RIMMANDRAKE_STRAIGHTEN_SLACK_SWITCH_CORD_EXIT_HIS_STATION_THREE: REAL. Cause: StripNub runs along a skewed, set-back strip into the switch stub.
- RIMMANDRAKE_OPEN_JAWABENCH_TEST_TOOLS_ON_ONE_SEVEN_SAVES: fixed in code by 5212e572cc (the cutover run, live, holds the companion files and owns the live read): REFUSED BY BUNDLE note, blocked on RIMMANDRAKE_PLAN_CUTOVER_ALL_GAMES_TO_ONE_SEVEN_HE_SEES_NO_NEED_FOR_ONE_SIX.

## Groups done

- Pole bases: three bases redrawn (codex edit, grafted below row 415 / 436 onto the untouched picture; tools
  /mnt/d/ClaudeWork/scratch/polebase/tools/graft.py), validate_sprite.py PASS, blind judge PASS on all three and STAYS
  on the seven others (design/concepts/GimmeSomeSlack/owner_captures/pole_base_redraw_judge_verdict_20261204.md),
  installed by art.py install. Closed at 714b1282b069; old beside new: design/concepts/GimmeSomeSlack/owner_captures/pole_base_redraw_old_new_20261204.png.
- Switch exit: new check T_SWITCH_EXIT_STRAIGHT_OFFLINE (SwitchExitChecks.cs, --switchexit-only), red on the parent (station 3
  5.9 deg, region 152/768), fix PoseStrip square + OnSwitchAxis, green 7/7; full T_CORE 6079/6080 (the one red: SliceGateChecks
  frame p95 8.8 ms at load 15.7, green alone 7.15 ms: --perdig-only 162/162); red_seen recorded. Evidence:
  design/concepts/GimmeSomeSlack/version/evidence/switch_exit_20261204/. Fresh read: FIX (bow dropped on the switch nub) + TEST GAP closed by the reader at bff9674194 / b6d492f533; closed at fcb5270856.

## Outcome

All three members have an outcome: two closed, one REFUSED BY BUNDLE (files held by the live cutover run) and blocked on it.
