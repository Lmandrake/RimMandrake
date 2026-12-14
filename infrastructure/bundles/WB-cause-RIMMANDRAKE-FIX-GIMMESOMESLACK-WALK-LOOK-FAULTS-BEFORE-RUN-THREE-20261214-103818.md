# WB-cause-RIMMANDRAKE-FIX-GIMMESOMESLACK-WALK-LOOK-FAULTS-BEFORE-RUN-THREE-20261214-103818

Worker: detached BENCH run, clone RIMMANDRAKE_FIX_WALK_LOOK_ARRIVAL_TWO_JUDGE_MISREADS.det (SteveDesktop). Started 2026-12-14.

## Members and class (step 1)

- RIMMANDRAKE_FIX_WALK_LOOK_ARRIVAL_TWO_JUDGE_MISREADS: 13 defects of GimmeSomeSlack walk look arrival 2 run 3 (capture
  walk_look_GimmeSomeSlack_20261214_004857, taken before 6f14070429).
  - ALREADY FIXED: 4 stitch seams (faults 1.3, 7.2, 8.9, 9.2) and the span shadow (fault 5.4), by 6f14070429.
  - REAL: fault 1.4. The judge called the base game's pulsing no-power lightning bolt over an unpowered lamp and heater "a
    yellow glow column". That bolt is visible at 2x on t01_x28_z30.png. The brief did not name it.
  - Routed to review (the owner's walk): faults 1.2, 6.2, 7.3, 3.5, 4.1, 4.2 and 8.5. They are calls of intent or of
    what the owner sees. Cord width measured 3 to 4 px on the straight run against 4 px on the loops, at 1:1.

## Groups done

- The brief now has a line on the no-power bolt (walk_look.BRIEF), d38c71a853. New case:
  t_the_brief_names_the_base_games_no_power_bolt, red on base and green after. Also, selftest_walk_look.py now fails a
  named case that does not exist. Before, that run ran nothing and passed.
- Fresh read (Codex gpt-6.2-sol) sealed. It repaired a test gap in the skipped-crop case, 7ca95863ae.
  selftest_walk_look PASS at 400568b196.

## Outcome

Member closed at d38c71a853 (repair 7ca95863ae).
