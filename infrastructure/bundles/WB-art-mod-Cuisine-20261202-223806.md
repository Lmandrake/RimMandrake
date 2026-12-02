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
- State: art judged by a blind rm-judge; install and publish follow the verdict.
