# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261210-091417

State: working. 1 member.

- `OPS_INGAME_VISIT_NO_PROGRESS_FYQL`: class REAL. The ring (Pyrelands visit 1: 1 bridge check owed, none run 4.8 h)
  read true state, and two tool faults fed it:
  - Queue place: `maturation_autonomy.resolve` popped `ingame_queue` on any launch, so each zero-token cert rerun
    (22:46, 00:11, 00:56 PST) cost Pyrelands its 20:11 place and GimmeSomeSlack (20:43) took ArchSmall at 01:04.
    Fixed ec0cc311f9 (test `queue_place_checks`, red first); the fresh reader sealed TEST GAP and repaired the test
    to drive the real tick at 6e1cd8877c (red on the pre-fix code, green after). Live since pointer 0d7aaae9cb:
    FlowWorks' cert rerun at 02:20 PST kept its 19:35 place.
  - No lane route: `sc_fire_walks_with_wind` (wind_burn_live.py) was Pyrelands' one check of 42 without a testq
    route. Routed at 81c97a772a (exit012 reader, map-size guard, testq block 42 of 42, red-seen). Lane run
    J20261210T101143Z-90cb02 ran it end to end but on a quicktest RM_TheRot map: FAIL 6 of 11 (SITE). Fixed
    03f6cb6577: site biome:RM_Pyrelands and the scene refuses another biome (UNMEASURED); red-seen 49 of 50.
- Pyrelands now owes no bridge check (ingame_testq bridge_checks []), so the stuck clock no longer counts it. The
  ring goes on as a true reading for UtilityCreatures (driver live since 00:32, debugging, no rows yet) and
  FlowWorks (visit 2, 2 bridge checks, autobuild live).

Open:
- 03f6cb6577 goes live when rm-tip-check moves the verified pointer past it (held at 9468c3dd20 on UNMEASURED
  checks). Then: `testq.py submit Pyrelands --checks sc_fire_walks_with_wind --visit 1 --purpose commission ...`.
- The FAIL row of J20261210T101143Z-90cb02, once ingested into
  design/concepts/Pyrelands/version/in_game/visit_1/rows.jsonl, is classed ENVIRONMENT FAULT (spoiled_by: the
  quicktest RM_TheRot site), per live_kinds.
- Pyrelands' queue place moved 00:57 -> 02:20 while it read `live` (02:15-02:24, the two lane jobs); its `owed` in
  that window is not recorded (ticks.jsonl keeps decision/aut/klass only). Hunt stopped there.
- FlowWorks' testq blocks read stale on unchanged code (testq_blocks.py check); FlowWorks' files belong to its live
  autobuild run.
