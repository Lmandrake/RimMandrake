# WB-art-mod-TerminalBiomes-20261202-213646

State: waiting on the owner's pick. 1 member, 0 closed.

- `RIMMANDRAKE_RESEAT_HEEMIN_FACINGS_DROPS_WHEN_IT_TURNS`: step A keep (his 2026-11-27 card owes new front and back
  views; his 2026-12-02 word accepts a diagonal view from above, as Vizhik A). Step B re-shaped: the stale reseat ask
  became "owner picks today, A or B"; the size check part stays. Step C: three new tries through the Codex image door
  plus the 2026-12-01 r1 try, fitted to the side view's bottom row with height just inside the facing-scale band (the
  Vizhik A recipe, body axis at least 30 degrees off horizontal). All four read ok on facing_scale_lint truth. A blind
  rm-judge passed two (A: length 97%/93% of the side, ranked first; B: 100%/96%, fins folded) and refused two (a lost
  fin; a different-looking design). Pick picture: D:\ClaudeWork\rimmandrake\showings\fish_front_back_20261202\heemin_pick.png
  (outcomes.json and evidence/heemin/ beside it, tools included). Nothing installed. Dated wait on his pick.
- Fixed with no ticket (the filing gate refused a hand-off): art_eval made a diagonal or overhead swimmer front/back a
  blocking fault (F_TOPDOWN, F_SOUTH_NOT_FRONT), which refused the 2026-12-01 Heemin r1 three rounds. Fix 2453eea900
  (selftest_art_eval red 2, then green). The fresh reader found it too broad (a rear-view south would pass) and
  repaired it at ffc045fc300 (codes stay blocking for swimmers; their meaning admits a diagonal view with a clear
  front or rear; severity@v7); file flagged, no third read. Lesson 20261203T000541Z-BENCH-polish-when-demotion.

Next: his pick (A, B or keep); then `art.py install` of the picked set and the size check part.
