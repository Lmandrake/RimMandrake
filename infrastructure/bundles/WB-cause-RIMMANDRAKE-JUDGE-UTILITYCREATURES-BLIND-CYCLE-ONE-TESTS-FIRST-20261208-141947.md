# WB-cause-RIMMANDRAKE-JUDGE-UTILITYCREATURES-BLIND-CYCLE-ONE-TESTS-FIRST-20261208-141947

State: refused (held). 1 member, 0 closed. One pipeline defect found and fixed (4fc0a0f404f3).

- `RIMMANDRAKE_SHOW_UTILITYCREATURES_SCENE_REPAIRS_BOTH_WAYS_LIVE`: REAL, REFUSED class `held`. The work is the
  first live run of sc_command_yard, sc_whole_season and sc_left_to_nature, each red on a planted fault and green on
  the build. `pipe off UtilityCreatures` (act ct_000778, the owner's pause of game content of 2026-12-07 9:40 AM PST,
  "Ends on his word") stands; FlowWorks is off too (ct_000782). Home written mod:UtilityCreatures (4e48cd2476); shaped
  with a cmd check on version/evidence/red_seen.json (ef9c731529, unmet now); refusal 979982a66b; dated wait to
  2026-12-15 (aa62f13ed4). Also owed before the live gate opens: version/build_state.md is older than 1cbb72449b
  (`mod_built.py check UtilityCreatures` names the census read of `git diff df756d4844 1cbb72449b`).
- Fault with no ticket, fixed: the Workshop tick launched this ticket on a stopped mod, because
  mod_work.hold_reading used heading_mod, which reads a title that names two mods (here UtilityCreatures and
  FlowWorks) as no mod. Fix 4fc0a0f404f3: mod_work.heading_head, used by hold_reading; test
  selftest_one_mod_rule.py::t_a_heading_mods_stop_holds_a_title_that_mentions_another red first (3 failures), then
  green; the list-dispatch promise a-title-only-mod-hold-blocks-workshop-and-codex-dispatch tightened. Fresh read
  sealed at D:\ClaudeWork\scratch\rimmandrake\fresh_reads\4fc0a0f404f34456670db3d5d210710e817cc2cf\: mod_work.py
  passed; two test gaps repaired by the reader at d0af7bfaf96.

Next: after `pipe on UtilityCreatures`, the Stage 6 visit runs the three scenes both ways (the census read first).
