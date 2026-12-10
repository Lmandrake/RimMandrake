# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261210-091417

State: restart 1 (2026-12-10 05:06 AM PST) ended LEFT OPEN on a dated wait (until 2026-12-12). 1 member: closed once
(8a2b28e9fc, ring class tool-fault), reopened by the live sweep on FlowWorks visit 2 (9 bridge checks owed, none run for
7.9 h), its tool faults fixed and seen live; the close (--sha c1649b09a7, tool-fault) waits only for the Operations
role's next launch (live_line: not yet).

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
record.

Restart 1 (FlowWorks visit 2, 05:08 PST on):
- The queue place holds: FlowWorks is first (19:35 PST) through five cert reruns. No Arch driver started since the
  clock began at 21:28 PST because: its own autobuild held the mod until 02:11; a zero-token cert rerun ran after
  each of its own Test Pilot fixes (03:51, 04:39, 04:47); and both Arch games went to other visits while FlowWorks
  was in a rerun (Pyrelands on ArchBig at 04:35, GimmeSomeSlack continuation 2 on ArchSmall at 04:54).
- Tool fault, routes: 4 of the 9 owed checks stage their own site and had no Steve lane route. sc_pit_crowd (a
  concept scene registered from its own file) at 79c07927fe; LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE, sc_tar_sheet_fire
  and LCB_LIT_CHEMFUEL_BLAST_THROWS (exit012 table; the blast's job deploys ExplosiveKnockback's proof build) at
  d5132beac5. Tests red first; FlowWorks blocks 55 of 64.
- Tool fault, the lane's `ran`: ingame_testq read the visit's early rows as runs of the visit, though to_run had
  already read them and owed the checks again after the C# fixes. The lane sent nothing for FlowWorks (checks {} and
  scripts {}), and 5 lane checks were hidden: sc_pit_reads and the 4 routes above. Fixed b5bd940973: only the
  visit's own rows.jsonl are its runs. Test red first.
- Live on fcb2ddef8c (06:26 PST): FlowWorks visit 2 owes 11 checks; the lane reading lists 6 (scripts:
  LCB_LIT_CHEMFUEL_BLAST_THROWS, LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE, sc_pit_crowd, sc_tar_sheet_fire; chains:
  sc_canal_fire, sc_pit_reads); 5 stay with an Arch driver (OL_OWNER_LOOK_READS, PIT_LOOK_1114_LIVE,
  WATER_ONE_SURFACE_LIVE, sc_ladder_weight, sc_tank_port_first_hose). Four of them read saves kept only on ArchBig
  whose headers name mods no lane tier holds; two run through the scene library, which has no lane reader. The
  set-down judge took that as not worth the touch (RIMMANDRAKE_ROUTE_FLOWWORKS_ARCH_ONLY_CHECKS_TO_STEVE_LANE,
  dropped). Its "32 of 37" figure was wrong: the true figure is 6 of 11, corrected by a ledger note.
- Fresh reads sealed: 79c07927fe (repair 7863a7564e), d5132beac5 (repair c0203d391d), b5bd940973 (repair
  ab4d3d8814); each sealed one TEST GAP in an older test and found no fault in the changed code.
- Seen on the way, not this bundle's: could_not_look_lint reads NEW or-empty places in coverage_judge.py (880, 888,
  895) and designer_stage.py (740, 2708), red on origin/main before this run's commits.

- Lane runs on the new routes: J20261210T143308Z-f42e02 LCB_LIT_CHEMFUEL_BLAST_THROWS PASS (EK proof build);
  J20261210T144717Z-ceadea LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE and sc_pit_crowd PASS 2. sc_tar_sheet_fire not yet run.
- Class guard: selftest_steve_idle_takeable.py --code-at c0203d391d, red before the fix (rimflow guard), committed
  c1649b09a7.

Next: rimflow close OPS_INGAME_VISIT_NO_PROGRESS_FYQL --sha c1649b09a7 --ring-class tool-fault --live
'role=Operations max_age=2d' once the Operations role has launched after c1649b09a7. The 5 Arch checks wait for a free
Arch game in queue order (FlowWorks is first).
