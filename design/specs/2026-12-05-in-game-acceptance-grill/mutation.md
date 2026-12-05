# Planted faults in Ignition: what the offline tests catch, and what only the live game can

Item: `RIMMANDRAKE_MUTATE_IGNITION_KERNELS_COUNT_FAULTS_ONLY_GAME_CATCHES`. Run on 2026-12-05 against origin/main at
`6129ab93d96` (Ignition 0.1.0 with the smoke repair `7621b0cb0d` and the wall change `5893d433536`).

## The finding in one paragraph

The offline tests of Ignition reach the kernels (`Source/Kernel/*.cs`) and nothing else. Of the 13 faults planted
only in a kernel, 12 went red offline, each in about 12 seconds. None of the 10 faults planted only in the game side
(`Source/Game/*.cs`: the per-tick code that decides which wind a puff reads, which emission is flame-born, when an
inflow source ends, when a switch gates a column) went red offline: the game side builds clean and the only offline
reads of it are name lists (`selftest_ignition_surface.py`) and two single-file stub compiles. The offline tests
re-create that wiring by hand inside each kernel test (for example, the repair's own test passes `Rise = 1` itself), so
a game side that forgets the wiring passes them. Fault P2 shows it directly: one character in `Game/Air.cs` brings the
real fault of 2026-12-04 back, and the whole offline suite, including the test written for that fault, stays green.
`selftest_ignition_scenes.py` (T_SCENE_DECISIONS) caught 0 of 24: it proves the scenes' `decide()` on made-up readings
and never runs mod code, so it cannot see a mod fault by design. The live rows are therefore the only instrument for
the game side, and each live row reads only the cells its scene stages.

## Method

- A copy of the repo layout under the agent storage root (`/mnt/d/ClaudeWork/scratch/ignition_mutation/root`): Ignition,
  `Utils`, `_Shared`, `contracts`, the Ignition design folders, the engine-proof simulator and the Cherry Picker list.
  No game, no repo tree and no deploy was touched.
- One fault at a time, from a pristine copy of `Source/`; each anchor was asserted to occur exactly once and the mutated
  file asserted different. Each fault: `winbuild.py` of `RimMandrake_Ignition.csproj` (the shipping DLL), then
  `selftest_ignition.py` (T_KERNEL_AND_CENSUS: case tables, the Python simulator, 140 C# kernel cases, `validation.py`
  static and mock, naming lint, the two stub compiles, the surface check), then `selftest_ignition_scenes.py`
  (T_SCENE_DECISIONS). The three offline rows of `test_table.json` that run `--only` are subsets of the second.
- Control: the unmutated copy through the same harness, green (build 0 errors, 10 of 10, 18 scenes read, 0 problems).
  The harness can see: 12 plants went red.
- Fault P1 is the real fault: the C# of `7621b0cb0d` reverted, and the two tests that know the repair removed
  (`fire_smoke_leaves_its_own_inflow`, added by the repair, and `mixed_smoke_keeps_its_flame_share`, added after it).
  With those tests left in, the revert fails to compile the test project, which is not a behavioural catch.
- Each fault is a patch in `mutation_faults/<ID>.diff`; `git apply mutation_faults/<ID>.diff` in the repo root plants it
  (all 24 checked with `git apply --check` on `6129ab93d96`). Rerun one: plant it in a copy, then
  `python3 src/RimMandrake/Ignition/selftest_ignition.py`.
- Seconds are the wall time of the whole `selftest_ignition.py` run that went red; the red step was `csharp_kernels`
  in every catch. The kernel harness alone is most of that time.
- The live column is a reading of the scene code, not a game run. Each is GUESS with a percent.

## The 24 rows

Columns: the fault and what a player would see; where it was planted; the offline result (MEASURED); for a survivor,
the Stage 6 row that would read FAIL (GUESS, from the scene code); what offline test could catch the same fault.
"Wiring test" means a fake-grid test that runs the game side's per-tick step (TickAir, TickWind, TickFire,
TickFireWeather, TickHotWalls) against `FakeWorld`, which today is not possible because that code lives in
`Source/Game/*.cs` and compiles only against Verse.

| id | fault (a player sees) | planted in | offline (MEASURED) | Stage 6 live row (GUESS) | offline test that could catch it |
|---|---|---|---|---|---|
| P1 | The real fault: a broad fire's own smoke rides its inflow back to the centre and never leaves; the plume reads as glow | Kernel and Game (revert of `7621b0cb0d`, its two tests removed) | survived; build clean; 10/10 in 12.2 s | none. MEASURED by history: on 2026-12-04 two visits passed 17 of 17 on a build with this fault. Reading agrees: `sc_fire_weather` bends a cold tar tracer, `sc_plumes.py:223` `grass_thinner_than_tar` still passes on thinner smoke. Stage 8 `sc_whole_fire.py:343` `plume_carries_P2` likely reads it | kernel test on a small fake grid: exactly `game_rules/fire_smoke_leaves_its_own_inflow`, written after the live sitting; it would have been red before |
| P2 | The same fault back from the game side: burning-cell smoke emitted with Rise 0 | `Game/Air.cs` CollectFireEmissions | survived; 10/10 in 15.0 s, including the test written for P1 (it passes Rise = 1 itself) | none, GUESS 65%: same reading as P1; Stage 8 `plume_carries_P2` likely | wiring test: a burning cell's emission reaches the plume kernel flame-born, and its smoke leaves a broad fire. Nothing today |
| P3 | Smoke thins four times faster; plumes short and faint | `Kernel/RM_PlumeKernel.cs` keep | caught by `csharp_kernels` (11 cases, first `plumes/wind_turn_leaves_old_trail_and_turns_new`) in 12.2 s | n/a | already offline |
| P4 | Head-height smoke never moves north or south | `Kernel/RM_PlumeKernel.cs` Step | caught by `csharp_kernels` (`game_rules/puffs_move_with_the_local_flow` and 2 more) in 13.4 s | n/a | already offline |
| P5 | A puff reads the wind of the mirrored cell (x, z swapped): it obeys a fan or lee across the diagonal | `Game/Air.cs` PuffWind | survived; 10/10 in 12.4 s | `sc_fire_weather` `smoke_bends_toward_heat` (`sc_fire_weather.py:303`), GUESS 75%: the tracer at (3,50) reads the wind at (50,3) | wiring test: a puff at an off-diagonal cell in a non-symmetric local field moves with the field at its own cell |
| P6 | Outdoor smoke shows and is breathed through solid walls | `Game/Air.cs` WriteAirFields | survived; 10/10 in 12.0 s | none, GUESS 70%: the one row that reads it, `sc_hot_wall` `sealed_far_air`, is in `DROPPED` (`sc_hot_wall.py:164`) | wiring test: the head-height field behind a wall reads zero from a plume on the far side. The kernel half (`WallBetween`) is tested; the call that passes it is not |
| P7 | New smoke laid upwind of the fire in a gale | `Kernel/RM_PlumeKernel.cs` emission | caught by `csharp_kernels` (`plumes/hard_wind_connected_trail`) in 13.6 s | n/a | already offline |
| P8 | Puff merge (over 4096 puffs: only a very big fire) drops the flame-born share; the real fault returns for the biggest fires | `Kernel/RM_PlumeKernel.cs` MergePuffs | survived; 10/10 in 16.8 s. The branch is reached offline (`plumes/merge_budget_conserves_mass_and_centroid`), but that case's puffs carry Rise 0 and it checks mass and centroid only | none, GUESS 80%: Stage 6 fires stay under the budget; Stage 8 maybe (about 40%) | kernel test on a small fake grid: the merge case with Rise set, asserting the mass-weighted Rise is kept |
| W1 | A fire blows air outward; nearby smoke and embers pushed away | `Kernel/RM_WindKernel.cs` SampleAt | caught by `csharp_kernels` (3 cases) in 11.8 s | n/a | already offline |
| W2 | The lee of a wall falls on its windward side | `Kernel/RM_WindKernel.cs` RM_WindLee | caught by `csharp_kernels` (`game_rules/weather_wind_has_a_lee_behind_walls`) in 12.8 s | n/a | already offline |
| W3 | Walls give no lee in the game's wind field | `Game/Wind.cs` TickWind | survived; 10/10 in 12.1 s | none, GUESS 70%: no scene reads a lee it stages | wiring test: the per-cell wind behind a staged wall is cut by `RM_WindLee.Share`. The kernel rule is tested; its use is not |
| W4 | A fan's blow and a fire's inflow pass through solid walls | `Game/Wind.cs` TickWind | survived; 10/10 in 12.1 s | `sc_fan` `facing_changes_drift` (`sc_fan.py:192`, read at `:132`), GUESS 80%: the next corridors' fans reach through the walls | wiring test: a fan's cell field stops at a wall |
| W5 | A prevailing bearing pushes the wind away from itself | `Kernel/RM_WindKernel.cs` SampleAt | caught by `csharp_kernels` (`wind/prevailing_bias_south_pull`, `wind/phase_trace_and_save_reload`) in 11.6 s | n/a | already offline |
| W6 | The wind never gusts, lulls or drifts | `Game/Wind.cs` TickWind | survived; 10/10 in 11.7 s | none, GUESS 85%: every scene forces its wind with a WindScript (envelope 1, no drift) | wiring test: the unforced wind at a cell changes over 600 ticks |
| F1 | The fire's head runs fastest upwind | `Kernel/RM_FireEdgeKernel.cs` TravelTicks | caught by `csharp_kernels` (`fire_edge/travel_case_table` and 3 more) in 10.6 s | n/a | already offline |
| F2 | Firefoam no longer stops the moving front | `Kernel/RM_FireEdgeKernel.cs` IsAvailable | caught by `csharp_kernels` (`fire_edge/safe_upwind_edge_query_and_submerged_foam_veto`) in 10.9 s | n/a | already offline |
| F3 | A fire a colonist beats out lights again at the next fire step | `Game/Fire.cs` TickFire | survived; 10/10 in 10.1 s | none reliably, GUESS 60%: no scene beats a fire (outside the home area); foamed cells still go out by `HasFirefoam`; only luck of staging in `sc_embers.py:202` or `sc_fire_edge.py:280` `foam_holds` | wiring test: a front cell marked put out stays out at the next fire step |
| F4 | Fire weather reads the roof backwards | `Kernel/RM_GameRulesKernel.cs` Exposed | caught by `csharp_kernels` (`game_rules/fire_weather_columns` and 2 more) in 10.3 s | n/a | already offline |
| F5 | A fire's inflow outlives the fire; air keeps drawing toward a burned-out patch | `Game/FireWeather.cs` TickFireWeather | survived; 9.5 s | `sc_fire_weather` `near_returns` (`sc_fire_weather.py:283`) by luck of staging, GUESS 40% that it reads FAIL | wiring test: after the last burning cell of a column goes out, no FireInflow source is left |
| F6 | A gale throws fewer embers than calm air | `Kernel/RM_EmberKernel.cs` EmberRate | caught by `csharp_kernels` (`embers/formula_case_tables`, 1 more) in 10.1 s | n/a | already offline |
| H1 | A hot wall never lights the fuel on its far face | `Game/HeatAshSky.cs` TickHotWalls | survived; 10/10 in 10.0 s | `sc_hot_wall` `touch_fuel_lit` (`sc_hot_wall.py:196`), GUESS 80% | wiring test: held time adds up while the far face is at or over IgniteHeat. `RM_HotWallRule.Ignites` is tested; the counter that feeds it is not |
| H2 | Ash lands upwind of the fire | `Kernel/RM_AshKernel.cs` Step | caught by `csharp_kernels` (6 ash cases) in 11.0 s | n/a | already offline |
| H3 | The fire weather switch off leaves the column, its loft and its drawn column | `Game/FireWeather.cs` TickFireWeather | survived; 10/10 in 12.1 s | none, GUESS 85%: `sc_settings` switches moving fire off too, so `weather_off` (`sc_settings.py:175`) reads 0 anyway; the fire-weather-only runs are plant overlays | wiring test: fire weather off with moving fire on gives no column and no loft |
| H4 | The red sun switch off still reddens the sky | `Kernel/RM_SkyKernel.cs` Redness | caught by `csharp_kernels` (`sky/redness_follows_density_and_clears`) in 12.2 s | n/a | already offline |

## The four counts

| count | value | evidence |
|---|---|---|
| caught offline | 12 of 24 | MEASURED: 12 of the 13 faults planted only in `Kernel/`; 0 of the 10 planted only in `Game/`; not the real fault P1 |
| caught only by a live row (the 17 Stage 6 rows) | 3 of 24 (P5, W4, H1), or 4 with F5 | GUESS 75% for the three; F5 GUESS 40% |
| caught by nothing (offline or Stage 6) | 8 of 24 (P1, P2, P6, P8, W3, W6, F3, H3), or 9 with F5 | P1 MEASURED (two live visits passed 17 of 17 with it on 2026-12-04); the other seven GUESS 70%. Stage 8 `sc_whole_fire` may catch P1 and P2 (GUESS 60%), P8 (GUESS 40%) |
| could move from live to offline | 4 of the 4 live-only catches (P5, W4, H1, F5), and all 12 survivors | GUESS 80%: each survivor is plain logic (no rendering, no pawn AI) a fake-grid test can decide; P1 and P8 need only a kernel test; the other ten need the game-side step to run offline first |

## What this says about the pipeline

- The live stage is spent on the wrong layer. Of the 12 faults the offline tests miss, the 17 live rows catch about 3.
  The other 8 or 9 reach the owner's walk. The real fault of 2026-12-04 is one of them, and the reason is general,
  not a missing row: each live scene stages a small, chosen place, so a fault outside that place is invisible.
- The hole is one seam: `Source/Game/*.cs` has no offline test of its behaviour. The kernels are well guarded (12 of
  13). The game side decides what feeds the kernels each tick, and every kernel test supplies those inputs by hand.
  A live row was the only instrument for that seam, and it is an expensive and narrow one.
- The repair that removes most of the live load: move the per-tick step logic (which emission is flame-born, which wind
  a puff and an ash parcel read, the lee and wall arguments, when an inflow source ends, the hold counter, the switch
  gates) out of `Game/*.cs` into one kernel-side step over `IIgnitionMap`, so `Game/*.cs` only reads and writes Verse.
  Then a fake-grid test runs the same step the game runs. `selftest_ignition.py` already compiles two game files
  against Verse stubs (`edifice_fuel`, `ash_depth_provider`); that pattern does not scale to `Air.cs` and `Wind.cs`,
  which read rooms, regions and listers. GUESS 80% that a step test catches 10 of the 10 game-side plants here.
- A live row stays worth its cost where the claim is the game's own behaviour: a pawn's job, a vanilla fire's size, a
  building's power, what the player sees painted. None of the 24 plants here needed the game to decide it.
- `selftest_ignition_scenes.py` (T_SCENE_DECISIONS) caught 0 of 24 and cannot catch a mod fault: it proves the
  scenes' decide() functions on readings it makes up. It guards the live rows, not the mod. Name it as such in the
  test table, or the table reads as if three offline rows guard the mod.
- Limits of this run: the faults were chosen by the same run that read the results (a floor, not a sample); the live
  column is a code reading, not a game run; a different scene staging would move the 3 or 4.
