# WB-cause-RIMMANDRAKE-FIX-GIMMESOMESLACK-WALK-LOOK-FAULTS-BEFORE-RUN-TWO-20261214-085659

Worker: detached BENCH run, clone RIMMANDRAKE_FIX_WALK_LOOK_JUDGE_BRIEF_AND_STITCH_SEAMS.det (SteveDesktop). Started 2026-12-14.

## Members and class (step 1)

- RIMMANDRAKE_FIX_WALK_LOOK_JUDGE_BRIEF_AND_STITCH_SEAMS: REAL, three parts.
  - Skipped crops: walk_look._judge_part checked the judge's opened crops only after its retry loop, so a judge that
    answered without opening crops was never asked for them (GimmeSomeSlack arrival 2, station 8: 10 crops).
  - Stitch seams: play_zoom stitched each 14 by 11-cell padded tile from shots of 7 by 4 cells on Steve2 (1280 by 720 px at
    96 px a cell); the judge read the seams at 672 px as faults (stations 6 and 8).
  - Eight claimed misreads (from the judged mod's steward): three confirmed by looking at the crops (steel wall read as a
    placeholder, a span's soft shadow read as a ground wire, a lamp matrix counted on whole.png); the other six are faults by
    the brief (how the mod's own draw looks or joins; the owner decides intent), routed to the owner's walk.

## Groups done

- All three parts in one commit, 6f14070429; tests in selftest_walk_look.py (t_a_crop_the_judge_skipped_is_asked_for_again,
  t_a_tile_is_one_shot, t_the_brief_names_base_game_walls_shadows_and_the_whole_pictures_scale), each red on base 943065a03d,
  green after. Tiles are sized by play_zoom.calibrate/fit and walk_look.tile_size (8 by 3 on Steve2) and shot with
  one_shot=True. Brief re-judge of the four tiles (one pass, 377,658 weighted tokens): the three misreads gone, 9 defects
  still named (D:\ClaudeWork\scratch\wl_rejudge.log).
- Fresh read (Codex gpt-6.2-sol) sealed; it repaired play_zoom (no calibration from a clipped probe) and added a two-retry
  test, 0773b22e62. selftest_walk_look, selftest_walk_stage, selftest_graffiti_play_zoom GREEN on that tip.
- Live: UNRUN, every game held (Steve1-3, ArchBig, ArchSmall); command: python3 src/RimMandrake/Utils/walk_stage.py
  GimmeSomeSlack --game Steve2 --stage-only. The next GimmeSomeSlack walk look exercises it for real.

## Outcome

Member closed at 6f14070429 (repair 0773b22e62).
