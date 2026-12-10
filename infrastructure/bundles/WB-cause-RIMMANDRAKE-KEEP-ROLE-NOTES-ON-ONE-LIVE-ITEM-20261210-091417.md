# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261210-091417

State: done. 1 member, 1 closed (8a2b28e9fc, ring class tool-fault).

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

After the site fix:
- Lane run J20261210T113915Z-6ed184 made a 250x250 RM_Pyrelands map; stage6_site refused it for hostile insects
  (UNMEASURED). 35d7ada819 sweeps the site. Lane run J20261210T123636Z-00a444 on the swept Pyrelands map read a real
  verdict: FAIL 8 of 11 (F and R lean downwind, control and black rain ok; the three "a line, never a flood" rows
  fail: 568 and 545 fires against a limit of 60). That row is the Pyrelands visit's own reading, for its reader.
- The RM_TheRot FAIL row (visit_1/rows.jsonl, J20261210T101143Z-90cb02) is classed ENVIRONMENT FAULT (23c2ee8ea8).
- Fresh read of 35d7ada819 sealed two TEST GAPs; the reader repaired both at f69cc37422 (both tests green).
- Pyrelands now has its own Arch driver (launched about 04:32 PST); UtilityCreatures' visit ended (exit not met).
  The ring that remains is FlowWorks visit 2 (9 bridge checks), waiting on its own autobuild and cert rerun.

Not explained (hunt stopped, record here): Pyrelands' queue place moved 00:57 -> 02:20 PST while it read `live`
(02:15-02:24, the two lane jobs); ticks.jsonl keeps decision/aut/klass only, so its `owed` in that window is not on
record. FlowWorks' testq blocks read stale on unchanged code (testq_blocks.py check); FlowWorks' files belong to its
live autobuild run.

Next: nothing in this bundle.
