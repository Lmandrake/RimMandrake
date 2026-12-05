# WB-kind-HEAVY-BACTA-TANK-ART-1-20261205-121504 (kind:HEAVY:BACTA_TANK_ART_1)

## BACTA_TANK_ART_1: REAL, done in part; the rest is routed to the Conductor
- Unblocked (the renders had landed 2026-10-10) and claimed.
- Judge 1 (fresh Opus, art_judge_brief): kept canister; cut tank bodies (geometry), droid (alpha), spray (subject).
- Tank bodies recomposed (`src/RimStarWars/Bacta/art_source/recomp_tank_body.py`); judge 2 kept set C.
- Installed canister + tank N/S/E: 6d5434d09cac. Verdicts: `infrastructure/state/delegated/2026-12-05/BACTA_TANK_ART_1.json`.
- Shaped: 3 parts met; the droid + spray redraws routed to the Conductor (fill_queue gate has no route for a delegated
  CUT of a non-creature). Job rows ready: `src/RimStarWars/Bacta/art_source/rerender_jobs_20261205.json`.
- Found and fixed: `art install` in a slim clone recorded old=null and skipped the kept-art guard: 605ce041fdad (test
  red first); fresh read: TEST GAP, repaired by the reader at 9c5a3bca42.
- Filed: RIMMANDRAKE_FIX_BACTA_FLUID_TURNS_WITH_TANK (fluid column ignores rotation, fills sideways; waits on the game
  work pause). Lesson: infrastructure/state/lessons/20261205T125451Z-BENCH-art-judge-cut-item-or-plain.md.
