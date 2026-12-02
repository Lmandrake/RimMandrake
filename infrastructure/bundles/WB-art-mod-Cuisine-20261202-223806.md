# WB-art-mod-Cuisine-20261202-223806

System: art:mod:Cuisine. Members: 1. Worker seat BENCH, clone COLD_STORAGE_CARBONFREEZE_REDRAW_INTERIM_ART.det.

## COLD_STORAGE_CARBONFREEZE_REDRAW_INTERIM_ART

- Class: REAL. Read against the code on 2026-12-02: `src/RimStarWars/Cuisine/Defs/RSW_CarbonFreezing.xml` still drew
  SerumCentrifuge, Chemfuel, ReinforcedBarrel, Milk and the vanilla simple meal; no carbon-steam effect existed.
- Outcome check: `python3 design/concepts/ColdStorage/version/art_owed_check.py carbon`, seen red (0 of 5 texPaths ours,
  4 packs share no own icon, no steam effecter); landed 0e013a9e6f; shaped cadc94d222.
- Group 1 (one cause: the line's art): press south/east/north (512, drawSize 3), charge, 4 packs, cream, burnt meal
  (256), steam fleck RSW_Fleck_CarbonSteam with EffecterDef RSW_CarbonSteam on all five press bills.
  Masters and the pick: `/mnt/d/ClaudeWork/scratch/carbon_art/` (guide.py, conform.py, *_v1.png, out/).
- Offline: selftest_coldstorage.py 214 passed 0 failed; modcheck/selftest_shipped_defs.py passed.
- Judge rounds: 4 blind rm-judge reads; all 11 pictures PASS (verdicts:
  `design/concepts/ColdStorage/version/art_judge/carbon_line_2026-12-02/README.md`).
- Landed 5de445cdb8 (art and defs); check fix 24d6540598; fresh reader PASS on the defs and repaired the check
  (0df13f9da0, exact-file match for Graphic_Single). Check exit 0 on main.
- In-game load (L1): UNRUN, no small_list.json for Cuisine or ColdStorage.
- State: CLOSED at 5de445cdb8. Bundle done.
