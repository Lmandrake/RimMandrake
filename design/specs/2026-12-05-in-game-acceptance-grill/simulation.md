# In-game acceptance (Stage 6), grilled: the Ignition replay and the policy simulator

Item RIMMANDRAKE_SIMULATE_IN_GAME_ACCEPTANCE_POLICIES_REPLAY_IGNITION. The question: why Ignition 0.1.0 took 11 runs in
9.5 hours at in-game acceptance on 2026-12-04, and what the stage costs as a whole, from a program, without a game.
Each number is tagged MEASURED (read from a named record or from the real code on git), SIMULATED (the simulator, 1000
seeded trials), or GUESS with a percent.

## What the tables show (five lines)

1. The present keying sends back almost everything, by design. All 40 Ignition commits that changed C# sent 15 to 18
   checks back [MEASURED]. The cause is that every check declares the shared frame whole (Wind.cs, RM_WindKernel.cs,
   Fixtures.cs, the map component, settings) [MEASURED, exercises.json]. Over 70 commits it sent back 733 checks
   [MEASURED]. The narrowest keying taken from scene code, (a), sends back 104 [MEASURED], but it is blind: it sent 0
   back for the smoke-transport fix 7621b0cb, which changed what sc_plumes observes [MEASURED]. Ignition is one coupled
   simulation: wind moves smoke, and smoke reaches every bar. No file or member keying separates its checks soundly
   [GUESS 85%].
2. Policy is the bigger lever, not keying. The present order (full pass, looks, one fix, then rerun the checks that fix
   voids) costs a median 1228 game minutes, 122M weighted tokens and 179 scenario runs [SIMULATED]. The records give
   172 scenario runs, about 1359 sitting minutes and 126.1M weighted tokens in 22 Ignition and plume runs [MEASURED],
   so the model matches the records. Looks first, then one batch of fixes, then one pass, costs 276 game minutes and
   35M tokens: 4.4 times fewer minutes [SIMULATED]. The minutes ranking holds at every swept value of every rate that
   no record gives [SIMULATED].
3. Narrowing the keying alone is not the fix. With a void share of 0.1, the present order still costs 340 minutes,
   and the batch policy then lets about 1 fault escape (median) [SIMULATED]. At the measured void share of 1.0, batch
   lets 0.15 escape on average and present 0.02 [SIMULATED].
4. Scripted passes cannot see experience faults. Four passes read 17 of 17 PASS with the red sky and the glowing plume
   present (visit 1 twice, visit 2) [MEASURED]. The owner's single 5-minute look named both [MEASURED]. Both were later
   decided offline by kernel tests: SkyTests at c98c4c4f, and game_rules/fire_smoke_leaves_its_own_inflow at 7621b0cb
   [MEASURED]. Kernel simulation first saves another 41 game minutes for +8.7M tokens [SIMULATED]. Three games cut wall
   time from 276 to 146 minutes, for 36 more game minutes [SIMULATED].
5. Finding F1, a defect of the relation: an edit to a scene's own decision (`decide()`, `_lethal()` in
   scenes/sc_breathing.py at 0cff8e86) reads "changed only in parts it does not reach". After such an edit, a check
   keeps its old PASS [MEASURED, `test_replay.py --strict` is red]. On 12-04 nothing showed it: the last rows were
   spoiled or FAIL, or the drivers reran the scenario by hand [MEASURED, visit rows].

The bigger problem, in one sentence: the stage uses the scripted pass as its fault finder, and it fixes one fault at a
time with a full void. In a coupled mod, each look-found fault therefore buys a whole pass. The pass is a regression
certificate. The fault finders are the looks and the kernels, and they come first.

## Findings beyond the brief

- F1 (above). Filed as RIMMANDRAKE_FIX_RELATION_SCENE_DECIDE_EDIT_READS_UNTOUCHED, outcome check
  `python3 design/specs/2026-12-05-in-game-acceptance-grill/sim/test_replay.py --strict`.
- F2: the exit gate (`build_match.compare`) and the visit brief (`maturation.ingame_to_run`) read the same commit
  differently. On 13 commits the relation sent checks back while the deployed mod hash did not change (C# without its
  DLL rebuild, test files, the test table), so the exit gate counted those rows [MEASURED, Part 1 tables]. The two
  readings meet again at the DLL rebuild commit. Visit 2's 17-of-17 was a true reading on both: b7f57b81 and c98c4c4f
  changed shipped C# [MEASURED].
- Before c3c3acdd, every live check's `reads` named `Source/` whole, so a test-only commit (e56163ad, SkyTests.cs) sent
  back all 17 [MEASURED]. After the narrowing, the frame files still send back 15 to 17 on every C# commit [MEASURED].
  The narrowing moved no count on 12-04.
- A commit that only rebuilds the DLL (for example 2cf6a73d, `Assemblies` alone) sends back every check, because each
  file whose `.srchash` line changed is "recompiled into the DLL (related whole)" when the parent's DLL was built from
  older text [MEASURED]. So a source fix and its rebuild each send the whole table back. The rule is on the safe side;
  any keying change must keep it.

## How to run it again

```
python3 design/specs/2026-12-05-in-game-acceptance-grill/sim/test_replay.py            # selftest, PASS (4 of 4)
python3 design/specs/2026-12-05-in-game-acceptance-grill/sim/test_replay.py --planted all        # red, 2 of 4 fail
python3 design/specs/2026-12-05-in-game-acceptance-grill/sim/test_replay.py --planted own_scene  # red, 2 of 4 fail
python3 design/specs/2026-12-05-in-game-acceptance-grill/sim/test_replay.py --strict   # red while F1 stands
python3 design/specs/2026-12-05-in-game-acceptance-grill/sim/test_sim.py               # simulator tests, PASS
python3 design/specs/2026-12-05-in-game-acceptance-grill/sim/replay.py --out design/specs/2026-12-05-in-game-acceptance-grill/sim/replay_out.json
python3 design/specs/2026-12-05-in-game-acceptance-grill/sim/sim.py --out design/specs/2026-12-05-in-game-acceptance-grill/sim/sim_out.json
python3 design/specs/2026-12-05-in-game-acceptance-grill/sim/render.py                 # rewrites the tables below
```

The replay runs today's code of `rerun_relation.py` and `build_match.py` (the present keying) on the test table and
exercises.json of each commit, read from git; `Relation.declare` takes the commit's exercises.json. The selftest's
expectations come from the records: visit 2's 17-of-17 build match at c3c3acdd (E1), visit 1's dn_calm_air rerun
after 0cff8e86 (E2), visit 2's dn_turn_north rerun after 4032ad37 (E3), and the item's 17-of-17 after the smoke fix
7621b0cb (E5). E2 and E3 add the stage's own rule (`maturation.ingame_to_run`): a check whose last row is not a PASS
runs. The test was seen red on two planted keyings (`all` sends every check back; `own_scene` sends a check back only
when its own scene file changed), and the simulator tests were seen red on two planted faults (a batch that fixes one
fault, and a keying that ignores the void share).

What the simulator leaves out [GUESS 70% that none of these changes the ranking]: owner availability (a look waits for
him at the desk), the restarts of a tainted process (visit 2 had two), harness faults beyond the spoil rate (the scene
repairs of passes 1 to 4), and a fix that breaks a bar in another scenario except through the wrong-fix rate.

<!-- BEGIN GENERATED -->
### Part 1, the replay: the present keying [MEASURED: the real rerun_relation on git history]

Each row: one commit that touched `src/RimMandrake/Ignition`, related against its parent with the test table and exercises.json of that commit. Count of the stage-6 checks sent back (18 before aa666b93 removed sc_air_and_escape, 17 after), their names when not all, and the reason the relation states for the first one. Exit gate: the same through `build_match.compare`, where a row whose deployed mod hash did not change counts whatever the relation says.

| commit | time (PST) | what changed | present: sent back | stated reason | exit gate |
|---|---|---|---|---|---|
| c388e3a2 | 12-03 00:31 | Assemblies(2), Source(1), Source/Game(8), Source/Kernel(2), Source/SelfTest(2), scenes(5) | 18 (all) | touched: Source/Game/Air.cs: declared whole file changed (no member names the check); Source/Game/Breathing.cs: declared whole file changed (no member names the check); S... | 18 |
| 42c0a895 | 12-03 00:53 | Source(1), Source/Game(4), Source/Kernel(1), Source/SelfTest(3) | 18 (all) | touched: Source/Game/Comps.cs: declared whole file changed (no member names the check); Source/Game/Fixtures.cs: declared whole file changed (no member names the check); ... | 0 |
| 2cf6a73d | 12-03 00:53 | Assemblies(2) | 18 (all) | touched: Source/Game/Comps.cs: recompiled into the DLL (its .srchash hash differs; related whole); Source/Game/Fixtures.cs: recompiled into the DLL (its .srchash hash dif... | 18 |
| 018d04bd | 12-03 01:03 | Assemblies(2), Source(1), Source/Game(3), Source/Kernel(1), Source/SelfTest(3) | 18 (all) | touched: Source/Game/Black.cs: recompiled into the DLL (its .srchash hash differs; related whole); Source/Game/Breathing.cs: declared whole file changed (no member names ... | 18 |
| 4f7787a8 | 12-03 01:15 | Assemblies(2), Source(1), Source/Game(3), Source/Kernel(1), Source/SelfTest(3) | 18 (all) | touched: Source/Game/Blast.cs: recompiled into the DLL (its .srchash hash differs; related whole); Source/Game/Fixtures.cs: declared whole file changed (no member names t... | 18 |
| 8bf3b27c | 12-03 02:10 | Source/Game(1), Source/Kernel(1), Source/SelfTest(1), scenes(6) | 18 (all) | touched: Source/Game/Fire.cs: declared whole file changed (no member names the check); Source/Kernel/RM_EmberKernel.cs: declared whole file changed (no member names the c... | 0 |
| 45672f29 | 12-03 02:10 | Source/Game(2), Source/Kernel(1), Source/SelfTest(1), scenes(3) | 18 (all) | touched: Source/Game/Breathing.cs: declared whole file changed (no member names the check); Source/Game/Fire.cs: declared whole file changed (no member names the check); ... | 0 |
| 50bc68bb | 12-03 02:10 | Assemblies(2) | 18 (all) | touched: Source/Game/Breathing.cs: recompiled into the DLL (its .srchash hash differs; related whole); Source/Game/Fire.cs: recompiled into the DLL (its .srchash hash dif... | 18 |
| a70c6f11 | 12-03 03:09 | scenes(1) | 0 |  | 0 |
| 236a5708 | 12-03 03:09 | Assemblies(2), Source/Game(3), Source/Kernel(2), Source/SelfTest(2), scenes(2) | 18 (all) | touched: Source/Game/Air.cs: declared whole file changed (no member names the check); Source/Game/Breathing.cs: declared whole file changed (no member names the check); S... | 18 |
| 40cf202d | 12-03 03:41 | Assemblies(2), Source/Game(3), Source/Kernel(3), Source/SelfTest(2), scenes(1) | 18 (all) | touched: Source/Game/Blast.cs: declared whole file changed (no member names the check); Source/Game/Fixtures.cs: declared whole file changed (no member names the check); ... | 18 |
| a0e68455 | 12-03 03:54 | Assemblies(2), Source(1), Source/Game(4), Source/Kernel(1), Source/SelfTest(1), scenes(3) | 18 (all) | touched: Source/Game/DunesAdapter.cs: recompiled into the DLL (its .srchash hash differs; related whole); Source/Game/Fixtures.cs: declared whole file changed (no member ... | 18 |
| 756f9ce0 | 12-03 04:09 | Defs(1), scenes(3) | 0 |  | 0 |
| 25075a84 | 12-03 04:12 | scenes(1) | 0 |  | 0 |
| a74a9956 | 12-03 04:20 | scenes(1) | 0 |  | 0 |
| 0ea624ca | 12-03 08:34 | Assemblies(2), Source(1), Source/Game(4), Source/Kernel(5), Source/SelfTest(7) | 18 (all) | touched: Source/Game/Blast.cs: declared whole file changed (no member names the check); Source/Game/Fixtures.cs: declared whole file changed (no member names the check); ... | 18 |
| fe5184d2 | 12-03 08:43 | Source/Game(3), Source/Kernel(3), Source/SelfTest(3) | 18 (all) | touched: Source/Game/Blast.cs: declared whole file changed (no member names the check); Source/Game/HeatAshSky.cs: declared whole file changed (no member names the check)... | 0 |
| b0ce5834 | 12-03 08:43 | Assemblies(2), Source/Game(1), Source/Kernel(1), Source/SelfTest(1) | 18 (all) | touched: Source/Game/Blast.cs: recompiled into the DLL (its .srchash hash differs; related whole); Source/Game/HeatAshSky.cs: recompiled into the DLL (its .srchash hash d... | 18 |
| 956ce473 | 12-03 08:47 | scenes(3) | 0 |  | 0 |
| 7939e400 | 12-03 09:08 | scenes(1), selftest_ignition_scenes.py(1) | 0 |  | 0 |
| 9f5cb473 | 12-03 10:27 | About(1), Assemblies(2), Defs(2), Source(1), Source/Game(15), Source/Kernel(4), Source/SelfTest(3), scenes(14), selftest_ignition_scenes.py(1) | 18 (all) | touched: Source/Game/Air.cs: declared whole file changed (no member names the check); Source/Game/Black.cs: declared whole file changed (no member names the check); Sourc... | 18 |
| 24a25f5b | 12-03 10:36 | Assemblies(2), Source/Game(8), Source/Kernel(1), Source/SelfTest(2), scenes(1), selftest_ignition_scenes.py(1) | 18 (all) | touched: Source/Game/Air.cs: declared whole file changed (no member names the check); Source/Game/Black.cs: declared whole file changed (no member names the check); Sourc... | 18 |
| f22319c7 | 12-03 10:43 | scenes(1), selftest_ignition_scenes.py(1) | 0 |  | 0 |
| e0cb9cb7 | 12-03 10:44 | Assemblies(2), Source/Game(3), scenes(1), selftest_ignition_scenes.py(1) | 18 (all) | touched: Source/Game/Air.cs: declared whole file changed (no member names the check); Source/Game/Black.cs: declared whole file changed (no member names the check); Sourc... | 18 |
| 535f98c5 | 12-03 10:51 | make_test_table.py(1), scenes(8), test_table.json(1) | 17 (air_and_escape, ash, black, blast, breathing, cover, embers, fan, fire_edge, fire_orders, fire_weather, hot_wall, plumes, red_sun, shelter, shimmer, turning_wind) | touched: its test-table entry changed (reads, command) | 0 |
| 19063078 | 12-03 11:03 | scenes(2), selftest_ignition_scenes.py(1) | 0 |  | 0 |
| 0187fe65 | 12-03 12:30 | Assemblies(2), Source/Game(2), scenes(3), selftest_ignition_scenes.py(1), test_table.json(1) | 18 (all) | touched: Source/Game/DunesAdapter.cs: declared whole file changed (no member names the check); Source/Game/HeatAshSky.cs: declared whole file changed (no member names the... | 18 |
| 7b3bf96e | 12-03 12:35 | scenes(1), selftest_ignition.py(1), selftest_ignition_scenes.py(1) | 0 |  | 0 |
| eb9f78f7 | 12-03 13:05 | Assemblies(2), Defs(1), Source/Game(2), Source/Kernel(1), Source/SelfTest(1), make_fixture_defs.py(1), scenes(8) | 18 (all) | touched: Source/Game/Breathing.cs: declared whole file changed (no member names the check); Source/Game/Fixtures.cs: declared whole file changed (no member names the chec... | 18 |
| 1488ae40 | 12-03 13:09 | scenes(1), selftest_ignition_scenes.py(1) | 0 |  | 0 |
| a6182ba3 | 12-03 13:53 | Defs(1), make_fixture_defs.py(1), scenes(2), selftest_ignition_scenes.py(1) | 0 |  | 0 |
| b3b9e02e | 12-03 14:08 | Source/Game(2), scenes(2), selftest_ignition_scenes.py(1) | 18 (all) | touched: Source/Game/Breathing.cs: declared whole file changed (no member names the check); Source/Game/Patches.cs: declared whole file changed (no member names the check... | 0 |
| c633c36a | 12-03 14:08 | Assemblies(2) | 18 (all) | touched: Source/Game/Breathing.cs: recompiled into the DLL (its .srchash hash differs; related whole); Source/Game/Patches.cs: recompiled into the DLL (its .srchash hash ... | 18 |
| 6c55f6e3 | 12-03 14:24 | Assemblies(2), Source/Kernel(1), Source/SelfTest(1) | 18 (all) | touched: Source/Kernel/RM_SmokePaint.cs: declared whole file changed (no member names the check); Source/SelfTest/GameRulesTests.cs: declared whole file changed (no membe... | 18 |
| 38771ba1 | 12-03 14:42 | Assemblies(2), Source/Kernel(1), Source/SelfTest(1) | 18 (all) | touched: Source/Kernel/RM_RoomExchangeKernel.cs: declared whole file changed (no member names the check); Source/SelfTest/GameRulesTests.cs: declared whole file changed (... | 18 |
| aa666b93 | 12-03 15:48 | Assemblies(2), Defs(1), Source/Game(4), Source/Kernel(3), Source/SelfTest(3), make_fixture_defs.py(1), scenes(9), selftest_ignition_scenes.py(1), test_table.json(1), validation.py(1) | 17 (all) | touched: validation.py: SCENES; Source/Game/Air.cs: declared whole file changed (no member names the check); Source/Game/Black.cs: declared whole file changed (no member ... | 17 |
| d762a805 | 12-03 20:55 | Assemblies(2), Defs(1), Source/Game(2), Source/Kernel(1), Source/SelfTest(1), make_fixture_defs.py(1), scenes(8), selftest_ignition.py(1), selftest_ignition_scenes.py(1) | 17 (all) | touched: Source/Game/Fixtures.cs: declared whole file changed (no member names the check); Source/Game/RM_GameIgnitionMap.cs: declared whole file changed (no member names... | 17 |
| 59fcc559 | 12-03 21:10 | Source/SelfTest(1), selftest_ignition.py(1) | 17 (all) | touched: Source/SelfTest/KernelTests.cs: declared whole file changed (no member names the check) | 0 |
| 012ba550 | 12-03 22:59 | scenes(1), selftest_ignition_scenes.py(1) | 0 |  | 0 |
| 2fb606f0 | 12-03 23:38 | selftest_ignition_scenes.py(1) | 0 |  | 0 |
| 5a451250 | 12-04 02:16 | Assemblies(2), Source/Game(2), Source/Kernel(1), Source/SelfTest(4), scenes(5), selftest_ignition_scenes.py(1), test_table.json(1) | 17 (all) | touched: Source/Game/Fire.cs: declared whole file changed (no member names the check); Source/Game/RM_IgnitionSave.cs: declared whole file changed (no member names the ch... | 17 |
| df767b08 | 12-04 02:20 | Source/Game(2), Source/Kernel(1), Source/SelfTest(2), selftest_ignition_surface.py(1) | 17 (all) | touched: Source/Game/Fire.cs: declared whole file changed (no member names the check); Source/Game/RM_IgnitionSave.cs: declared whole file changed (no member names the ch... | 0 |
| a578ad6f | 12-04 02:24 | Assemblies(2) | 17 (all) | touched: Source/Game/Fire.cs: recompiled into the DLL (its .srchash hash differs; related whole); Source/Game/RM_IgnitionSave.cs: recompiled into the DLL (its .srchash ha... | 17 |
| 169c559a | 12-04 04:23 | Assemblies(2), Source/Game(2), Source/Kernel(1), Source/SelfTest(1), scenes(3), test_table.json(1) | 17 (all) | touched: Source/Game/Black.cs: declared whole file changed (no member names the check); Source/Game/Breathing.cs: declared whole file changed (no member names the check);... | 17 |
| 5de8f97c | 12-04 04:57 | scenes(2), selftest_ignition_scenes.py(1) | 0 |  | 0 |
| f6909e98 | 12-04 05:12 | Source/Game(2), Source/Kernel(1), scenes(3), selftest_ignition_scenes.py(1) | 17 (all) | touched: Source/Game/Fire.cs: declared whole file changed (no member names the check); Source/Game/Generated/RM_SurfaceFields.g.cs: declared whole file changed (no member... | 0 |
| a52e2766 | 12-04 05:13 | Assemblies(2) | 17 (all) | touched: Source/Game/Fire.cs: recompiled into the DLL (its .srchash hash differs; related whole); Source/Game/Generated/RM_SurfaceFields.g.cs: recompiled into the DLL (it... | 17 |
| d5d08f5d | 12-04 06:25 | scenes(1), selftest_ignition_scenes.py(1) | 0 |  | 0 |
| 5ec4d45d | 12-04 06:43 | selftest_ignition_scenes.py(1) | 0 |  | 0 |
| 9ab96d20 | 12-04 07:10 | scenes(1), selftest_ignition_scenes.py(1) | 0 |  | 0 |
| cb1b609f | 12-04 07:35 | selftest_ignition_scenes.py(1) | 0 |  | 0 |
| aa6f003c | 12-04 08:26 | scenes(1), selftest_ignition_scenes.py(1) | 0 |  | 0 |
| 9422fee0 | 12-04 08:32 | scenes(1), selftest_ignition_scenes.py(1) | 0 |  | 0 |
| 4138139a | 12-04 08:45 | scenes(1), selftest_ignition_scenes.py(1) | 0 |  | 0 |
| 185655ba | 12-04 10:36 | northstar(1) | 0 |  | 0 |
| 0cff8e86 | 12-04 12:02 | scenes(1), selftest_ignition_scenes.py(1) | 0 |  | 0 |
| b7f57b81 | 12-04 12:50 | Assemblies(2), Source/Game(2), scenes(1), selftest_ignition.py(1) | 17 (all) | touched: Source/Game/DunesAdapter.cs: declared whole file changed (no member names the check); Source/Game/HeatAshSky.cs: declared whole file changed (no member names the... | 17 |
| c98c4c4f | 12-04 13:31 | Assemblies(2), Defs(1), Source/Game(2), Source/Kernel(1), Source/SelfTest(1), make_fixture_defs.py(1), scenes(4), selftest_ignition.py(1) | 17 (all) | touched: Source/Game/Generated/RM_SurfaceFields.g.cs: declared source text changed; Source/Game/HeatAshSky.cs: declared whole file changed (no member names the check); So... | 17 |
| e56163ad | 12-04 13:38 | Source/SelfTest(1), scenes(1), selftest_ignition.py(1) | 17 (all) | touched: Source/SelfTest/SkyTests.cs: declared whole file changed (no member names the check) | 0 |
| cc57935b | 12-04 13:39 | Assemblies(2), Source/Game(1), Source/Kernel(1), Source/SelfTest(1), northstar(1) | 17 (all) | touched: Source/Game/HeatAshSky.cs: declared whole file changed (no member names the check); Source/Kernel/RM_SkyKernel.cs: declared whole file changed (no member names t... | 17 |
| 878e9d09 | 12-04 13:44 | Source/SelfTest(1) | 17 (all) | touched: Source/SelfTest/SkyTests.cs: declared whole file changed (no member names the check) | 0 |
| c3c3acdd | 12-04 14:23 | exercises.json(1), make_test_table.py(1), test_table.json(1) | 17 (all) | touched: its test-table entry changed (reads) | 0 |
| 4032ad37 | 12-04 16:25 | scenes(1), selftest_ignition_scenes.py(1) | 0 |  | 0 |
| 7dae0914 | 12-04 17:44 | scenes(1), selftest_ignition_scenes.py(1) | 0 |  | 0 |
| 7621b0cb | 12-04 20:52 | Assemblies(2), Source/Game(2), Source/Kernel(4), Source/SelfTest(1), test_table.json(1) | 17 (all) | touched: Source/Game/Air.cs: declared whole file changed (no member names the check); Source/Game/Wind.cs: declared whole file changed (no member names the check); Source... | 17 |
| 56218593 | 12-04 21:20 | scenes(1) | 0 |  | 0 |
| cba6b4f5 | 12-04 21:33 | scenes(1) | 0 |  | 0 |
| 5893d433 | 12-04 21:51 | Source/Kernel(2), Source/SelfTest(1) | 15 (ash, black, blast, breathing, cover, embers, fan, fire_weather, hot_wall, plumes, red_sun, settings, shelter, shimmer, turning_wind) | touched: Source/Kernel/RM_PlumeKernel.cs: declared whole file changed (no member names the check); Source/Kernel/RM_RoomExchangeKernel.cs: declared whole file changed (no... | 0 |
| 745c3e1d | 12-04 21:51 | Assemblies(2) | 15 (ash, black, blast, breathing, cover, embers, fan, fire_weather, hot_wall, plumes, red_sun, settings, shelter, shimmer, turning_wind) | touched: Source/Kernel/RM_PlumeKernel.cs: recompiled into the DLL (its .srchash hash differs; related whole); Source/Kernel/RM_RoomExchangeKernel.cs: recompiled into the ... | 15 |
| a1f8dfb4 | 12-04 23:02 | validation.py(1) | 0 |  | 0 |

### Part 1, the same commits under three other keyings [MEASURED: real relation code; (b) is a record proxy]

(a) each check declares the C# members that its scene names (`declaration_check.Evidence.wanted` at that commit), and nothing else of the C#. (b) present, but a check sent back by kernel C# alone goes back only when the same commit changed a kernel test that names a changed member (a proxy: no kernel test was run). (c) no check goes back before the last fix of a batch; a batch is the commits between two recorded live runs (scene_runs.jsonl), sent back once at its last commit, from its first parent.

| commit | time (PST) | present | (a) members from scene | (b) kernel result changed | (c) batch end |
|---|---|---|---|---|---|
| c388e3a2 | 12-03 00:31 | 18 | 7 (black, breathing, cover, embers, fan, fire_edge, hot_wall) | 18 | 18 |
| 42c0a895 | 12-03 00:53 | 18 | 6 (air_and_escape, ash, fire_edge, fire_orders, hot_wall, plumes) | 18 | 0 |
| 2cf6a73d | 12-03 00:53 | 18 | 17 (air_and_escape, ash, blast, breathing, cover, embers, fan, fire_edge, fire_orders, fire_weather, hot_wall, plumes, red_sun, settings, shelter, shimmer, turning_wind) | 18 | 18 |
| 018d04bd | 12-03 01:03 | 18 | 5 (black, breathing, embers, fire_edge, hot_wall) | 18 | 18 |
| 4f7787a8 | 12-03 01:15 | 18 | 1 (blast) | 18 | 18 |
| 8bf3b27c | 12-03 02:10 | 18 | 0 | 18 | 0 |
| 45672f29 | 12-03 02:10 | 18 | 2 (breathing, hot_wall) | 18 | 0 |
| 50bc68bb | 12-03 02:10 | 18 | 2 (breathing, hot_wall) | 18 | 18 |
| a70c6f11 | 12-03 03:09 | 0 | 0 | 0 | 0 |
| 236a5708 | 12-03 03:09 | 18 | 2 (breathing, hot_wall) | 18 | 18 |
| 40cf202d | 12-03 03:41 | 18 | 0 | 18 | 18 |
| a0e68455 | 12-03 03:54 | 18 | 5 (ash, black, breathing, embers, fire_edge) | 18 | 18 |
| 756f9ce0 | 12-03 04:09 | 0 | 0 | 0 | 0 |
| 25075a84 | 12-03 04:12 | 0 | 0 | 0 | 0 |
| a74a9956 | 12-03 04:20 | 0 | 0 | 0 | 0 |
| 0ea624ca | 12-03 08:34 | 18 | 3 (ash, blast, red_sun) | 18 | 0 |
| fe5184d2 | 12-03 08:43 | 18 | 0 | 18 | 0 |
| b0ce5834 | 12-03 08:43 | 18 | 3 (ash, blast, red_sun) | 18 | 0 |
| 956ce473 | 12-03 08:47 | 0 | 0 | 0 | 0 |
| 7939e400 | 12-03 09:08 | 0 | 0 | 0 | 18 |
| 9f5cb473 | 12-03 10:27 | 18 | 9 (air_and_escape, black, breathing, embers, fire_edge, hot_wall, plumes, red_sun, shelter) | 18 | 0 |
| 24a25f5b | 12-03 10:36 | 18 | 6 (air_and_escape, black, embers, fire_edge, plumes, shelter) | 18 | 0 |
| f22319c7 | 12-03 10:43 | 0 | 0 | 0 | 0 |
| e0cb9cb7 | 12-03 10:44 | 18 | 0 | 18 | 0 |
| 535f98c5 | 12-03 10:51 | 17 | 0 | 17 | 0 |
| 19063078 | 12-03 11:03 | 0 | 0 | 0 | 18 |
| 0187fe65 | 12-03 12:30 | 18 | 1 (fire_weather) | 18 | 0 |
| 7b3bf96e | 12-03 12:35 | 0 | 0 | 0 | 0 |
| eb9f78f7 | 12-03 13:05 | 18 | 2 (breathing, hot_wall) | 18 | 0 |
| 1488ae40 | 12-03 13:09 | 0 | 0 | 0 | 0 |
| a6182ba3 | 12-03 13:53 | 0 | 0 | 0 | 0 |
| b3b9e02e | 12-03 14:08 | 18 | 4 (black, breathing, embers, fire_edge) | 18 | 0 |
| c633c36a | 12-03 14:08 | 18 | 5 (black, breathing, embers, fire_edge, hot_wall) | 18 | 0 |
| 6c55f6e3 | 12-03 14:24 | 18 | 0 | 18 | 0 |
| 38771ba1 | 12-03 14:42 | 18 | 0 | 18 | 0 |
| aa666b93 | 12-03 15:48 | 17 | 17 (all) | 17 | 17 |
| d762a805 | 12-03 20:55 | 17 | 0 | 17 | 0 |
| 59fcc559 | 12-03 21:10 | 17 | 0 | 17 | 0 |
| 012ba550 | 12-03 22:59 | 0 | 0 | 0 | 17 |
| 2fb606f0 | 12-03 23:38 | 0 | 0 | 0 | 0 |
| 5a451250 | 12-04 02:16 | 17 | 1 (black) | 17 | 0 |
| df767b08 | 12-04 02:20 | 17 | 0 | 17 | 0 |
| a578ad6f | 12-04 02:24 | 17 | 0 | 17 | 17 |
| 169c559a | 12-04 04:23 | 17 | 5 (black, breathing, embers, fire_edge, hot_wall) | 17 | 0 |
| 5de8f97c | 12-04 04:57 | 0 | 0 | 0 | 0 |
| f6909e98 | 12-04 05:12 | 17 | 0 | 17 | 0 |
| a52e2766 | 12-04 05:13 | 17 | 0 | 17 | 17 |
| d5d08f5d | 12-04 06:25 | 0 | 0 | 0 | 0 |
| 5ec4d45d | 12-04 06:43 | 0 | 0 | 0 | 0 |
| 9ab96d20 | 12-04 07:10 | 0 | 0 | 0 | 0 |
| cb1b609f | 12-04 07:35 | 0 | 0 | 0 | 0 |
| aa6f003c | 12-04 08:26 | 0 | 0 | 0 | 0 |
| 9422fee0 | 12-04 08:32 | 0 | 0 | 0 | 0 |
| 4138139a | 12-04 08:45 | 0 | 0 | 0 | 0 |
| 185655ba | 12-04 10:36 | 0 | 0 | 0 | 0 |
| 0cff8e86 | 12-04 12:02 | 0 | 0 | 0 | 0 |
| b7f57b81 | 12-04 12:50 | 17 | 0 | 17 | 0 |
| c98c4c4f | 12-04 13:31 | 17 | 0 | 17 | 0 |
| e56163ad | 12-04 13:38 | 17 | 0 | 17 | 0 |
| cc57935b | 12-04 13:39 | 17 | 1 (red_sun) | 17 | 0 |
| 878e9d09 | 12-04 13:44 | 17 | 0 | 17 | 0 |
| c3c3acdd | 12-04 14:23 | 17 | 0 | 17 | 17 |
| 4032ad37 | 12-04 16:25 | 0 | 0 | 0 | 0 |
| 7dae0914 | 12-04 17:44 | 0 | 0 | 0 | 0 |
| 7621b0cb | 12-04 20:52 | 17 | 0 | 17 | 17 |
| 56218593 | 12-04 21:20 | 0 | 0 | 0 | 0 |
| cba6b4f5 | 12-04 21:33 | 0 | 0 | 0 | 0 |
| 5893d433 | 12-04 21:51 | 15 | 0 | 15 | 0 |
| 745c3e1d | 12-04 21:51 | 15 | 0 | 15 | 15 |
| a1f8dfb4 | 12-04 23:02 | 0 | 0 | 0 | 0 |
| **total sent back** | 70 commits | **733** on 42 commits | **104** on 21 | **733** on 42 | **297** on 17 |

Exit gate total: 509 sent back on 29 commits [MEASURED].

### Part 2, the policy simulator [SIMULATED: 1000 seeded trials each, seed 20261205; median [p10 to p90]]

End: every found fault fixed and every scenario decided once since the last fix that voided it. Rates: the table below this one.

| policy | game minutes | wall minutes | weighted tokens (M) | scenario runs | agent runs | fix runs | faults escaped (mean) |
|---|---|---|---|---|---|---|---|
| present | 1228 [1114 to 1389] | 1228 [1114 to 1389] | 122.3 [112.0 to 139.5] | 179 [162 to 203] | 41 [38 to 47] | 13 [12 to 15] | 0.02 |
| batch | 276 [194 to 371] | 276 [194 to 371] | 35.1 [26.8 to 44.0] | 38 [24 to 53] | 8 [6 to 10] | 3 [2 to 4] | 0.15 |
| batch3 | 312 [221 to 419] | 146 [111 to 194] | 35.1 [27.0 to 43.7] | 38 [25 to 52] | 8 [6 to 10] | 3 [2 to 4] | 0.15 |
| kernel_first | 235 [176 to 327] | 235 [176 to 327] | 43.8 [39.3 to 53.5] | 32 [22 to 47] | 8 [7 to 11] | 3 [3 to 5] | 0.15 |

Rates and their sources:

| rate | value | source |
|---|---|---|
| scenarios | 10 | MEASURED: live_plan.md, 10 dense scenarios decide the 17 stage-6 checks |
| n_faults | 12 | MEASURED count of mod faults found and fixed from live pass 1 to the walls fix (commit messages 0187fe65, eb9f78f7, aa666b93, d762a805, 5a451250, 169c559a, b7f57b81, c98c4c4f, 7621b0cb, 5893d433): 12; the hidden count is a GUESS, swept 4 to 20 |
| mix | {"physics": 0.67, "integration": 0.17, "experience": 0.16} | MEASURED from those 12: physics a kernel decides 8 (room exchange, ember loft, black regrowth, seedling hide, breathable clear, black worker, ash eligibility, walls airflow), game integration 2 (FuelAt stuff, wander), experience 2 (red sky, plume glow) |
| detect.scene | {"physics": 0.78, "integration": 0.8, "experience": 0.0} | MEASURED: scenes found 7 of the 9 physics+integration faults that stood in a pass (passes 1 to 3); experience 0 of 2 across 4 passes (visit 1 two passes, visit 2, 17 of 17 PASS with both present) |
| detect.owner | {"physics": 0.3, "integration": 0.1, "experience": 1.0} | MEASURED experience 2 of 2 in one 5-minute look (early look 2026-12-04); physics GUESS (the plume that could not leave was a physics fault he saw as glow), swept |
| detect.judge | {"physics": 0.2, "integration": 0.1, "experience": 0.5} | GUESS: no judge looked beside the live game (judge_beside could not reach it, visit 2); blind-round looks found 3 mod faults in stages 4-5 (6c55f6e3, 38771ba1, aa666b93 shelter); swept 0.1 to 0.9 |
| detect.kernel | {"physics": 0.7, "integration": 0.0, "experience": 0.5} | GUESS: both experience faults were decided offline once named (SkyTests on the real PlumeKernel, c98c4c4f; game_rules/fire_smoke_leaves_its_own_inflow, 7621b0cb), and 8 of 12 faults were fixed with a kernel test; a kernel written before the fault is named sees fewer; swept 0.3 to 0.9 |
| min_scenario | 5.9 | MEASURED: visit 2 ran the 10 scenarios 3:22 to 4:21 PM PST (59 min); scene_runs.jsonl gap median 4.7 min (p25 2.6, p75 8.3, 147 gaps under 20 min) |
| min_restart | 6.0 | MEASURED: visit 2 bridge taken 3:16, launched (99 s), first scenario 3:22 PM PST |
| min_judge_look | 5.0 | GUESS: captures of a staged scene, no live record |
| min_owner_look | 15.0 | MEASURED: his early look took 5 minutes (item note); the walk save build took 9 minutes (visit 2, 4:46 to 4:55 PM PST) |
| tok_scenario | 240000.0 | MEASURED: visit 1 driver 4,568,930 weighted over about 22 scenario runs, visit 2 driver 3,562,693 over about 15 (run_spend.jsonl, out.json) |
| tok_sitting | 1000000.0 | GUESS: a sitting's fixed part (deploy, rows, summary, save) |
| tok_fix_single | 4470000.0 | MEASURED median of the single-fault runs: route visit-one failures 1,711,455; tame red sky 4,468,615; show plume grey 2,070,025 + 447,526 + 7,198,772 (out.json) |
| tok_batch_base | 3000000.0 | MEASURED fit: builder repair-batch runs 5.6M to 10.0M weighted for 3 to 8 repairs each (out.json of build-ignition-first-version, 12-03 to 12-04) |
| tok_batch_per_fault | 1000000.0 | the same fit |
| tok_judge_look | 500000.0 | GUESS: a judge_beside packet and verdict |
| tok_kernel_per_scenario | 1000000.0 | GUESS: one kernel case set per scenario's claims (the red-sky SkyTests and the inflow game rule were each one part of a 1.7M to 4.5M run) |
| p_spoil | 0.21 | MEASURED: scene_runs.jsonl, 34 of 165 unplanted runs APPARATUS FAULT or COULD NOT LOOK |
| p_wrong_fix | 0.1 | MEASURED: 1 of about 10 mod fixes was wrong (0187fe65, repaired by its fresh reader at b7f57b81) |
| void_share | 1.0 | MEASURED (Part 1): 40 of 40 Ignition commits that changed C# sent 15 to 18 of the checks back under the present keying; swept 0.1 to 1.0 for a narrower keying |
| restart_per_pass | 1.0 | MEASURED: each pass of 12-04 ran in its own sitting with a restart |

Sweeps of the rates that no record gives, or gives thinly (medians; rank by game minutes, then by tokens) [SIMULATED, 1000 trials each]:

| rate | value | rank by game minutes | rank by tokens | present min / M tokens | batch | batch3 | kernel_first | batch escaped |
|---|---|---|---|---|---|---|---|---|
| detect.judge.experience | 0.1 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1231 / 122.1 | 276 / 35.1 | 312 / 35.1 | 235 / 43.8 | 0.0 |
| detect.judge.experience | 0.3 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1225 / 122.1 | 276 / 35.1 | 312 / 35.1 | 235 / 43.8 | 0.0 |
| detect.judge.experience | 0.5 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 276 / 35.1 | 312 / 35.1 | 235 / 43.8 | 0.0 |
| detect.judge.experience | 0.7 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1230 / 122.3 | 276 / 35.1 | 312 / 35.1 | 235 / 43.8 | 0.0 |
| detect.judge.experience | 0.9 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1225 / 122.3 | 276 / 35.1 | 312 / 35.1 | 235 / 43.8 | 0.0 |
| detect.kernel.physics | 0.3 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 276 / 35.1 | 312 / 35.1 | 268 / 47.6 | 0.0 |
| detect.kernel.physics | 0.5 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 276 / 35.1 | 312 / 35.1 | 256 / 47.0 | 0.0 |
| detect.kernel.physics | 0.7 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 276 / 35.1 | 312 / 35.1 | 235 / 43.8 | 0.0 |
| detect.kernel.physics | 0.9 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 276 / 35.1 | 312 / 35.1 | 211 / 42.0 | 0.0 |
| detect.kernel.experience | 0.0 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 276 / 35.1 | 312 / 35.1 | 243 / 44.6 | 0.0 |
| detect.kernel.experience | 0.25 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 276 / 35.1 | 312 / 35.1 | 239 / 44.0 | 0.0 |
| detect.kernel.experience | 0.5 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 276 / 35.1 | 312 / 35.1 | 235 / 43.8 | 0.0 |
| detect.kernel.experience | 0.75 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 276 / 35.1 | 312 / 35.1 | 227 / 42.9 | 0.0 |
| detect.owner.experience | 0.5 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 282 / 34.9 | 316 / 34.9 | 244 / 44.5 | 0.0 |
| detect.owner.experience | 0.75 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 282 / 35.1 | 316 / 35.1 | 244 / 44.9 | 0.0 |
| detect.owner.experience | 1.0 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 276 / 35.1 | 312 / 35.1 | 235 / 43.8 | 0.0 |
| detect.owner.physics | 0.1 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1225 / 122.3 | 288 / 35.4 | 318 / 35.4 | 256 / 46.7 | 0.0 |
| detect.owner.physics | 0.3 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 276 / 35.1 | 312 / 35.1 | 235 / 43.8 | 0.0 |
| detect.owner.physics | 0.6 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1230 / 122.3 | 256 / 33.9 | 295 / 33.9 | 211 / 41.8 | 0.0 |
| p_spoil | 0.05 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1042 / 114.6 | 241 / 33.4 | 277 / 33.4 | 194 / 42.0 | 0.0 |
| p_spoil | 0.1 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1095 / 116.8 | 253 / 33.9 | 289 / 33.9 | 215 / 42.7 | 0.0 |
| p_spoil | 0.21 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 276 / 35.1 | 312 / 35.1 | 235 / 43.8 | 0.0 |
| p_spoil | 0.3 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1361 / 127.6 | 306 / 36.1 | 342 / 36.1 | 259 / 45.4 | 0.0 |
| n_faults | 4 | kernel_first < batch < batch3 < present | batch3 < batch < kernel_first < present | 459 / 41.2 | 205 / 19.5 | 229 / 19.5 | 174 / 29.3 | 0.0 |
| n_faults | 8 | kernel_first < batch < batch3 < present | batch3 < batch < kernel_first < present | 846 / 84.5 | 262 / 29.9 | 295 / 29.7 | 205 / 37.0 | 0.0 |
| n_faults | 12 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 276 / 35.1 | 312 / 35.1 | 235 / 43.8 | 0.0 |
| n_faults | 20 | kernel_first < batch < batch3 < present | batch3 < batch < kernel_first < present | 1991 / 202.8 | 294 / 45.1 | 330 / 44.9 | 272 / 56.6 | 0.0 |
| void_share | 0.1 | kernel_first < batch < batch3 < present | batch3 < batch < kernel_first < present | 340 / 85.8 | 164 / 26.6 | 188 / 26.6 | 140 / 38.1 | 1.0 |
| void_share | 0.3 | kernel_first < batch < batch3 < present | batch3 < batch < kernel_first < present | 540 / 94.0 | 217 / 32.0 | 247 / 31.8 | 176 / 40.2 | 0.0 |
| void_share | 0.6 | kernel_first < batch < batch3 < present | batch3 < batch < kernel_first < present | 830 / 106.0 | 250 / 33.9 | 289 / 33.7 | 209 / 42.2 | 0.0 |
| void_share | 1.0 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 276 / 35.1 | 312 / 35.1 | 235 / 43.8 | 0.0 |
| tok_kernel_per_scenario | 500000.0 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 276 / 35.1 | 312 / 35.1 | 235 / 38.8 | 0.0 |
| tok_kernel_per_scenario | 1000000.0 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 276 / 35.1 | 312 / 35.1 | 235 / 43.8 | 0.0 |
| tok_kernel_per_scenario | 2000000.0 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 276 / 35.1 | 312 / 35.1 | 235 / 53.8 | 0.0 |
| tok_kernel_per_scenario | 4000000.0 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 276 / 35.1 | 312 / 35.1 | 235 / 73.8 | 0.0 |
| min_judge_look | 2.0 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1184 / 122.3 | 270 / 35.1 | 306 / 35.1 | 230 / 43.8 | 0.0 |
| min_judge_look | 5.0 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1228 / 122.3 | 276 / 35.1 | 312 / 35.1 | 235 / 43.8 | 0.0 |
| min_judge_look | 15.0 | kernel_first < batch < batch3 < present | batch < batch3 < kernel_first < present | 1371 / 122.3 | 296 / 35.1 | 332 / 35.1 | 249 / 43.8 | 0.0 |
<!-- END GENERATED -->
