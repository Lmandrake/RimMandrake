A PawnKindDef's first texPath is often a young life stage, not the adult static. flyer_census.py took the first texPath as body_tex, so RSW_Beldon read BeldonYoung and the flyer plan judged the wrong static. Read the adult static from the LAST lifeStages/li bodyGraphicData/texPath. Fixed in 63f0f5f3e9; selftest_flyer_gate census_cases runs the census and expects RSW_Beldon, RSW_Uvak and RSW_Neebray at their adult tex.
item: FLYER_TIER_ONE_REBUILD_REDO_ROWS_FIRST
home: src/RimMandrake/Utils/art/flyer_census.py
