# WB-cause-RIMMANDRAKE-FIX-FLOWWORKS-WALK-LOOK-FAULTS-BEFORE-RUN-TWO-20261214-121708

Worker: detached BENCH run, clone RIMMANDRAKE_RECORD_FLOWWORKS_WALK_LOOK_JUDGE_ERRORS_RUN_TWO.det (SteveDesktop). Started 2026-12-14.

## Members and class (step 1)

- RIMMANDRAKE_RECORD_FLOWWORKS_WALK_LOOK_JUDGE_ERRORS_RUN_TWO: REAL. The same designed and base-game looks were faulted on
  arrival 4 run one and run two, because neither the walk-look brief nor the FlowWorks station lines name them.
  - Verified on the tiles and the code: the pit is lit by the game's sun (RM_PitReliefMath.SunFromCastVect, FaceLight;
    station 3 west face 88.8, east face 64.3, north band 60.7); owner card 2026-11-15 (a colonist is not swallowed by a
    pit); owner card 2026-11-13 (water grows bluer with depth); locked bar pit_depth_reads_beside_pawn (one thin black
    edge line); owner 2026-10-24 (the sluice gate lifts up); the base-game battery, rice sprout and pawn sun shadow.
  - Not judge errors: the N-S bridge towers (St 64-67) do not show in the pictures; the St 31 mooring posts and the St 97
    winch line stay faulted 2-3 of 3. These three are noted on RIMMANDRAKE_REDRAW_FLOWWORKS_WALK_LOOK_ART_FAULTS_WITH_CODEX.

## Groups done

- One commit, 4efb0eee06: walk_look.py BRIEF (five base-game draws), selftest case
  t_the_brief_names_base_game_upright_draws_and_low_sun (red before, green after), 24 station lines in FlowWorks
  walk_stage.json, one promise on design/specs/2026-12-13-walk-needs-a-judged-look/boundary.md.
- 3-pass re-judge of the arrival-4 run-two captures (23 stations, then the 7 revised stations):
  D:\ClaudeWork\scratch\fwjudge2\rejudge\walk_look.json and D:\ClaudeWork\scratch\fwjudge2\rejudge2\walk_look.json.
  The designed looks are no longer named. The lines that stay named are real or undecided faults on old-build captures.

## Outcome

Member closed at 4efb0eee06.
