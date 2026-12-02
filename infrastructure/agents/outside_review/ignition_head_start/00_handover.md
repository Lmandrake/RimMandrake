# Ignition Offline Head Start — Handover (`outside-review/ignition-head-start`)

**Work item:** `RIMMANDRAKE_START_IGNITION_OFFLINE_HEAD_START_ON_WORK_DESKTOP`  
**Prepared:** `Wed Dec  2 11:51:12 PST 2026` on Work Desktop (`macOS`, `/opt/homebrew/bin/dotnet` `8.0.134`, `Python 3.12.14`)  
**Branch:** `outside-review/ignition-head-start` (branched from `origin/main` at `fd98a0b59d`)  
**Pushed tip SHA:** `5f1337a275f9704276405195c60f9ce43cc3f332`  
**Mod identity:** `src/RimMandrake/Ignition/`, `mandrake.rm.ignition`, `RimMandrake: Ignition`, `RM_`, `RimMandrake.Ignition`

---

## 1. Exact list of files built (25 files, all under `src/RimMandrake/Ignition/`)

No file outside `src/RimMandrake/Ignition/` was added or modified. Zero paths in `infrastructure/agents/gemini_worker/hands_off.txt`, `VERSION.json`, `locked_bars.json`, `stage_record.json`, `test_table.json`, `infrastructure/state/ledger/`, or any other mod were touched.

### Package skeleton & RimWorld Mod Settings
- `src/RimMandrake/Ignition/.hashignore`
- `src/RimMandrake/Ignition/About/About.xml`
- `src/RimMandrake/Ignition/Source/RimMandrake_Ignition.csproj` (`net472`, RimWorld 1.6 assembly project — UNRUN on macOS)
- `src/RimMandrake/Ignition/Source/RM_IgnitionMod.cs` (`Mod` subclass + Harmony bootstrap skeleton)
- `src/RimMandrake/Ignition/Source/RM_IgnitionSettings.cs` (`ModSettings` UI + `Scribe_Values.Look` + `SnapshotDefaults`/`ResetFields` + `ToKernelSettings()`)

### Pure C# kernels (zero `Verse`, `RimWorld`, or `UnityEngine` dependencies; `net472` + `net8.0` clean)
- `src/RimMandrake/Ignition/Source/Kernel/RM_IgnitionTypes.cs` (`Cell2`, `Vec2`, `WindSample`, `FuelKind`, `FuelCatalog`, `BurnRecord`, `IIgnitionMap`, `IgnitionMath`, `DeterministicRng` SplitMix64, `MinHeap<T>`)
- `src/RimMandrake/Ignition/Source/Kernel/RM_IgnitionSettingsData.cs` (pure C# settings data: all 13 feature toggles default ON + tuning controls + `ShippedDefaults()` / `AllOff()`)
- `src/RimMandrake/Ignition/Source/Kernel/RM_WindKernel.cs` (wind composition with saved phase & seeds, slow bearing drift, gust/lull envelopes, optional prevailing bearing bias, bounded local fan & fire-inflow sources, calm zero vector, `WindEnabled=false` neutral fallback)
- `src/RimMandrake/Ignition/Source/Kernel/RM_FireEdgeKernel.cs` (exact port of `sim/kernel.py`: `TravelTicks`, `LifetimeTicks`, sparse priority-queued `HeatLink` preserving credit across wind turns, diagonal corner-link eligibility, `FuelCovered`/`FuelExposed`, submerged/firefoam veto, `TrySelectSafeEdgeIgnition` upwind-edge query with calm fallback, burn cause/actor lineage, save/load snapshot)
- `src/RimMandrake/Ignition/Source/Kernel/RM_EmberKernel.cs` (exact port of `sim/embers.py`: `SourceHeat`, `EmberRate`, `FlightSeconds`, `DriftSpeed`, `DriftStep`, `IgnitionChance`, `EmberFlight.RemainingHeat`, `Coordinates`, `ProjectLanding`, Poisson emission on 60-tick interval, mid-flight wind turns, survival after source expiration, save/load snapshot)
- `src/RimMandrake/Ignition/Source/Kernel/RM_PlumeKernel.cs` (exact port of `sim/plumes.py`: `SmokePuff`, `ExpandWallEmissions`, spatial bin index `BIN=8`, `OutdoorDensity`, immediate-index `Withdraw`, hard-wind segmented trail, `MergePuffs` within `PUFF_BUDGET=4096` conserving mass/centroid/variance, save/load snapshot)
- `src/RimMandrake/Ignition/Source/Kernel/RM_RoomExchangeKernel.cs` (exact port of `sim/rooms.py` extended cleanly to multi-room `RoomDescriptor` and optional roof chimney/smoke-hole ports: floor/head/roof layers, downward mixing, open/burned door & wall breach exchange, outside plume ingress, non-negative store clamp, save/load snapshot)
- `src/RimMandrake/Ignition/Source/Kernel/RM_IgnitionContractsKernel.cs` (`RM_BlastDeduplicator` reload-safe event dedup, `RM_BreathingKernel` warning-before-collapse latch + mask/goggles/lungless/BlindSmoke rules, `RM_HotWallKernel` bounded air-sealed conduction & cooling, `RM_BlackSafetyKernel` safe-black eligibility)

### Case tables & offline C# test harness (`net8.0`)
- `src/RimMandrake/Ignition/generate_case_tables.py` (reads `design/specs/2026-12-01-ignition-engine-proof/sim` directly; supports `--check`)
- `src/RimMandrake/Ignition/Source/SelfTest/CaseTables/wind_cases.json`
- `src/RimMandrake/Ignition/Source/SelfTest/CaseTables/fire_edge_cases.json`
- `src/RimMandrake/Ignition/Source/SelfTest/CaseTables/ember_cases.json`
- `src/RimMandrake/Ignition/Source/SelfTest/CaseTables/plume_cases.json`
- `src/RimMandrake/Ignition/Source/SelfTest/CaseTables/room_exchange_cases.json`
- `src/RimMandrake/Ignition/Source/SelfTest/RimMandrakeIgnition.SelfTest.csproj`
- `src/RimMandrake/Ignition/Source/SelfTest/FakeWorld.cs` (fake 250×250 map, fake tick clock, fake wet line, fake barn & rooms)
- `src/RimMandrake/Ignition/Source/SelfTest/KernelTests.cs` (37 test cases across 7 suites: `wind`, `fire_edge`, `embers`, `plumes`, `rooms`, `contracts`, `settings`)
- `src/RimMandrake/Ignition/Source/SelfTest/Program.cs`

### First functional script & offline selftest (`T_KERNEL_AND_CENSUS`)
- `src/RimMandrake/Ignition/validation.py` (registers all 19 scenes from `design/concepts/Ignition/scenes.json`, runs STATIC checks, `--mock`, `--criteria`, `--list-scenes`, and cleanly returns `UNMEASURED` on `--scene <id>` without live bridge)
- `src/RimMandrake/Ignition/selftest_ignition.py` (matches the exact `T_KERNEL_AND_CENSUS` path in `design/concepts/Ignition/version/test_table.json`; runs case-table freshness, kept Python sim, C# kernel harness on macOS or WSL/Windows `dotnet.exe`, `validation.py` STATIC + `--mock`, and `naming_lint.py`)

---

## 2. Exact commands run and measured results

### Final clean full offline pass (`[measured]`)
Command:
```bash
python3 src/RimMandrake/Ignition/selftest_ignition.py
```
Measured output (exit code `0`):
```text
PASS [case_tables]: CASE_TABLES: PASS (5/5 tables match kept simulator)
PASS [python_sim]: OK
PASS [csharp_kernels]: IGNITION_KERNELS (all): PASS (37/37 passed, 0 failed)
PASS [validation_static]: STATIC: PASS (0 findings; 19 scenes, 13 feature toggles checked)
PASS [validation_mock]: MOCK: PASS (19/19 scenes staged)
PASS [naming_lint]: 0 violations on src/RimMandrake/Ignition [RimMandrake]
IGNITION_SELFTEST: PASS (5/5 checks passed)
```

Live-scene offline refusal check (`[measured]`):
```bash
python3 src/RimMandrake/Ignition/validation.py --scene sc_turning_wind
```
Measured output (exit code `1`):
```text
UNMEASURED: live RimWorld bridge execution for scene 'sc_turning_wind' requires Archmagi (Windows) with built Ignition assembly and live game.
```

Kept Python simulator baseline (`[measured]`):
```bash
cd design/specs/2026-12-01-ignition-engine-proof/sim && python3 -m unittest -v
```
Measured output (exit code `0`): `Ran 28 tests in 0.705s — OK`.

### Red-then-green planted-fault proofs (`[measured]`, all 9 faults reverted & verified absent)

| # | Target / Suite | Planted Fault | Command | Measured RED (rc=1) | Measured GREEN after revert (rc=0) |
|---|---|---|---|---|---|
| 1 | `RM_WindKernel.cs` (`wind`) | Zeroed `pull = 0.0` (ignored prevailing bearing bias) | `python3 src/RimMandrake/Ignition/selftest_ignition.py --only wind` | `FAIL [wind/prevailing_bias_south_pull]: bearing_deg: expected 57.771759263341011, got 31.403198660620017`; `FAIL [wind/phase_trace_and_save_reload]: step[0].vx: expected 4.5110008526290395, got 7.491931602441797`; `IGNITION_KERNELS (wind): FAIL (8/10 passed, 2 failed)` | `IGNITION_KERNELS (wind): PASS (10/10 passed, 0 failed)` |
| 2 | `RM_FireEdgeKernel.cs` (`fire_edge`) | Reset `accumulated = 0.0` in `Replan` (dropped preheated credit on wind turn) | `python3 src/RimMandrake/Ignition/selftest_ignition.py --only fire_edge` | `FAIL [fire_edge/oblique_wind_and_turn_scenario]: after.count: expected 3403, got 3322`; `IGNITION_KERNELS (fire_edge): FAIL (6/7 passed, 1 failed)` | `IGNITION_KERNELS (fire_edge): PASS (7/7 passed, 0 failed)` |
| 3 | `RM_EmberKernel.cs` (`embers`) | Returned uncooled `Heat` from `RemainingHeat` | `python3 src/RimMandrake/Ignition/selftest_ignition.py --only embers` | `FAIL [embers/flight_coordinates_remaining_heat_and_projection]: remaining_heat: expected 0.90059084738167594, got 1.3999999999999999`; `IGNITION_KERNELS (embers): FAIL (2/3 passed, 1 failed)` | `IGNITION_KERNELS (embers): PASS (3/3 passed, 0 failed)` |
| 4 | `RM_PlumeKernel.cs` (`plumes`) | Multiplied merged puff mass by `0.9` in `MergePuffs` | `python3 src/RimMandrake/Ignition/selftest_ignition.py --only plumes` | `FAIL [plumes/merge_budget_conserves_mass_and_centroid]: conserved mass: expected 6000, got 5399.9999999997826`; `IGNITION_KERNELS (plumes): FAIL (3/4 passed, 1 failed)` | `IGNITION_KERNELS (plumes): PASS (4/4 passed, 0 failed)` |
| 5 | `RM_RoomExchangeKernel.cs` (`rooms`) | Zeroed door `exchange = 0.0` in `ExchangeRoom` | `python3 src/RimMandrake/Ignition/selftest_ignition.py --only rooms` | 6 failures (`open_one_hearth`, `open_two_hearths`, `burned_door_vents_like_open_door`, `east_wall_breach_vents_outside`, `open_door_admits_outside_plume`, `chimney_vents_dirty_two_hearth_room_below_harm`); `IGNITION_KERNELS (rooms): FAIL (2/8 passed, 6 failed)` | `IGNITION_KERNELS (rooms): PASS (8/8 passed, 0 failed)` |
| 6 | `RM_IgnitionContractsKernel.cs` (`contracts`) | Returned `true` on duplicate ID in `RM_BlastDeduplicator.TryAccept` | `python3 src/RimMandrake/Ignition/selftest_ignition.py --only contracts` | `FAIL [contracts/blast_deduplication_across_reload]: duplicate rejected`; `IGNITION_KERNELS (contracts): FAIL (3/4 passed, 1 failed)` | `IGNITION_KERNELS (contracts): PASS (4/4 passed, 0 failed)` |
| 7 | `RM_FireEdgeKernel.cs` (`settings` All-Off) | Commented out `if (settings != null && !settings.MovingFireEnabled) return;` | `python3 src/RimMandrake/Ignition/selftest_ignition.py --only settings` | `FAIL [settings/defaults_all_on_and_all_off_clean_noop]: AllOff must not advance custom moving edge: expected 1, got 1840`; `IGNITION_KERNELS (settings): FAIL (0/1 passed, 1 failed)` | `IGNITION_KERNELS (settings): PASS (1/1 passed, 0 failed)` |
| 8 | `RM_IgnitionSettings.cs` (`validation.py` STATIC) | Flipped `shimmerEnabled = false;` default | `python3 src/RimMandrake/Ignition/validation.py` | `FINDING: RM_IgnitionSettings.cs toggle shimmerEnabled default is 'false', expected 'true'`; `STATIC: FAIL (1 finding(s))` | `STATIC: PASS (0 findings; 19 scenes, 13 feature toggles checked)` |
| 9 | `wind_cases.json` (`selftest_ignition.py` freshness) | Tampered `"schema"` tag in `wind_cases.json` | `python3 src/RimMandrake/Ignition/selftest_ignition.py` | `FAIL [case_tables] (rc=1): STALE .../wind_cases.json`; `IGNITION_SELFTEST: FAIL (4/5 checks passed)` | `IGNITION_SELFTEST: PASS (5/5 checks passed)` |

---

## 3. What is UNRUN (requires Archmagi / Windows + RimWorld 1.6)

The Work Desktop (macOS) has no RimWorld Managed DLLs (`Assembly-CSharp.dll`, `UnityEngine.dll`, `0Harmony.dll`) and no live RimWorld instance. The following are explicitly **UNRUN**:

1. **RimWorld `net472` assembly build** (`src/RimMandrake/Ignition/Source/RimMandrake_Ignition.csproj`, compiling `RM_IgnitionMod.cs`, `RM_IgnitionSettings.cs`, `SettingsKitCore.cs`/`SettingsKitDrawer.cs`, and `Kernel/*.cs`):
   ```bash
   python3 src/RimMandrake/Utils/winbuild.py Ignition
   ```
2. **Offline selftest via Windows/WSL `dotnet.exe` staging path** (`selftest_ignition.py` includes WSL-to-Windows staging when `dotnet.exe` is detected; only the macOS `/opt/homebrew/bin/dotnet` path was executed here):
   ```bash
   python3 src/RimMandrake/Ignition/selftest_ignition.py
   ```
3. **Small-list membership & deploy verification**:
   ```bash
   python3 src/RimMandrake/Utils/small_list.py check
   python3 src/RimMandrake/Utils/deploy_custom_mods.py --mod Ignition
   ```
4. **All 19 Stage-6 live scenes** (`sc_turning_wind` .. `sc_whole_fire`, `sc_air_and_escape`) and in-game Mod Settings UI / save-reload checks:
   ```bash
   python3 src/RimMandrake/Ignition/validation.py --scene <scene_id>
   ```
5. **Moving Dunes shared buried-cache extension** (deliberately untouched on this branch; belongs to the Archmagi builder).

---

## 4. What the Archmagi builder must check first

1. **Build `RimMandrake_Ignition.csproj` first (`winbuild.py Ignition`)**:
   - Confirm `SettingsKitDrawer.SearchBox` / `SettingsKitDrawer.ResetButton` and `RimMandrake.Shared.SettingScope` signatures in `src/RimMandrake/_Shared/SettingsKit/` match `RM_IgnitionSettings.cs` cleanly on `net472`, and verify `RM_IgnitionTypes.cs` / `Kernel/*.cs` compile with zero warnings/errors against `net472` (`Microsoft.NETFramework.ReferenceAssemblies`).
2. **Extend Moving Dunes buried-cache service before wiring Ignition ash burial**:
   - In `src/RimMandrake/MovingDunes/Source/Thing_BuriedCache.cs` (lines 104–119), `TickRare()` currently checks `Position.GetSandDepth(Map)` and `DuneFieldRegistry.MaterialOn(Map)`. Per `design/concepts/Ignition/plan.md` (lines 36–41) and `small_list.json`, extend `Thing_BuriedCache` with a saved covering-material / depth-provider identity (defaulting to sand for existing caches so old saves keep reading `SandGrid`) so an ash cache reads Ignition's ash depth without forcing the sand grid, and overlapping sand + ash caches only reveal when their own covering material clears.
3. **Wire RimWorld `MapComponent` & Harmony adapters onto the pure kernels**:
   - Feed real map cells, wetness, firefoam, submerged veto, rooms/doors/chimneys, and `Verse.Fire` instances through `IIgnitionMap` and `RoomDescriptor` into `RM_WindKernel`, `RM_FireEdgeKernel`, `RM_EmberKernel`, `RM_PlumeKernel`, `RM_RoomExchangeKernel`, and `RM_IgnitionContractsKernel`.
   - Keep `Source/Kernel/*.cs` strictly Verse-free: `RimMandrakeIgnition.SelfTest.csproj` will immediately fail if a `using Verse;` or `using UnityEngine;` slips into `Source/Kernel/`.
4. **Contract & handoff nuances to watch**:
   - **Embers ride `movingFireEnabled`**: per `plan.md` line 167, there is no separate ember toggle — when `movingFireEnabled` is ON, every fire emits embers; when OFF, `RM_EmberKernel` launches no new embers and drains existing airborne flights without igniting.
   - **Deterministic RNG & save/load**: `RM_EmberKernel` uses saveable `DeterministicRng` (SplitMix64) and `RM_WindKernel` uses saved `PhaseBias`/`PhaseGust`/`PhaseLull` + `BiasSeed`/`GustSeed`; wire these directly into `ExposeData()` on the map component so mid-flight and wind-phase reloads match without drift. Note that Python `embers.py` uses Mersenne Twister (`random.Random`) for Poisson draws while C# uses SplitMix64, so `ember_cases.json` pins all deterministic physics formulas (`source_heat`, `ember_rate`, `flight_seconds`, `drift_speed`, `drift`, `ignition_chance`, `remaining_heat`, `coordinates`, `project`) to `1e-9` and exercises end-to-end stochastic invariants (calm range, mid-flight wind turn, source-death survival, reload parity) directly in C#.
   - **Pyrelands fire-clock contract**: `RM_FireEdgeKernel.TrySelectSafeEdgeIgnition` implements the upwind-edge selection / wait-when-blocked / calm-fallback contract; wire the public entry point for Pyrelands' handoff without naming Pyrelands items inside Ignition.
   - **`test_table.json` alignment**: `T_KERNEL_AND_CENSUS` already points at `src/RimMandrake/Ignition/selftest_ignition.py` and the 19 live scenes point at `src/RimMandrake/Ignition/validation.py --scene <id>`; expand `selftest_ignition.py` with mixed-list contract census fixtures as each adopting caller wires up, and do not mark `test_table.json` pass rows until Archmagi runs them.
