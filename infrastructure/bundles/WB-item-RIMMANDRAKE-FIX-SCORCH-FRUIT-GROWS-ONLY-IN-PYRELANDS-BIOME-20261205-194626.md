# WB-item-RIMMANDRAKE-FIX-SCORCH-FRUIT-GROWS-ONLY-IN-PYRELANDS-BIOME-20261205-194626

System: item:RIMMANDRAKE_FIX_SCORCH_FRUIT_GROWS_ONLY_IN_PYRELANDS_BIOME. Worker: detached BENCH run, 2026-12-05.

| member | class | outcome | ledger |
|---|---|---|---|
| RIMMANDRAKE_FIX_SCORCH_FRUIT_GROWS_ONLY_IN_PYRELANDS_BIOME | ALREADY FIXED by 1dfcb023dc (landed before this run) | home mod:Pyrelands, shaped (cmd: selftest_pyrelands_native_plant_spawn.py, holds), closed at 1dfcb023dc | home 3f4aef1888, shape 62e25de6b2, close 5d38c985cd |

Evidence: selftest_pyrelands_native_plant_spawn.py and selftest_pyrelands_conditions_not_biome.py PASS 2/2 on this clone.
Every scorch-fruit spawn path was read: the fire-tick roll and yesterday's fire are gated by RM_FireEcoKernel.NativePlantSpawn;
ExplosiveGrowth's scorch-fruit row sows Quickgrass, never a pod; only Pyrelands.xml lists the pod as a wild plant; vanilla
1.6 has no plant self-reproduction. No code, def or art changed in this run; no polish owed; no fresh reader owed.

State: all members have an outcome. Bundle done.
