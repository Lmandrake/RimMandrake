<!-- Source: Work Desktop read-only audit, 2026-12-01 01:45 AM PST, subagent f5c266e2-c6c3-4566-beaf-28397e70cbe8 (parent 347e25ee-32c3-4c4c-bf8c-10491d828bf8) -->

# Bridge C# Companion Audit: High-Traffic Tools (194 Files / 467 Tools)

Completed read-only code review of `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/` (194 `.cs` files, 467 `[Tool]` methods parsed and cross-checked).

### Verification Summary (Checked Clean)
- **Thread marshaling (`MainThread.InvokeAsync` / `OneHop`)**: Verified all 467 `[Tool]` methods. Every tool mutating or reading `Map`/`Pawn`/`Thing`/`World` runs inside `ctx.MainThread.InvokeAsync` or `JawaBenchHandsCore.OneHop`. The 6 tools without `MainThread` are `jawa/canal_dig` (always-fail stub), `jawa/load_stall_probe` (deliberately off-thread), `jawa/nulltex_probe` (selftest prefix returns `false` before Unity's `GUI.DrawTexture` body runs), `jawa/tps_test_attribution` (static bool toggle), `jawa/tps_report` (lock-guarded report), and `jawa/type_visibility` (see Section B).
- **Harmony profile-gate coverage (`JawaBenchCompanionSafety.Install`)**: All 467 `[Tool]` methods are `public` and return `Task<object>` or `object` (zero visibility or return-type gaps; zero duplicate tool names). All 11 tools in `JawaBenchRunLockCore.ReadActions` declare matching `string action` (or `string type` + `string method` for `jawa/static_call`) parameters.
- **Collection modification during iteration**: `jawa/destroy_batch`, `jawa/clear_ui`, `jawa/set_plants`, `jawa/world_objects_set`, `jawa/world_objects_remove`, `jawa/world_settlements_import`, and `jawa/pawn_health` (`permanent` / `healAll`) all snapshot live RimWorld lists with `.ToList()` before mutating.
- **ArgGuard & reserved keys**: Zero `[ToolParameter(Name = ...)]` aliases and zero parameter-name collisions with `JawaBenchSafetyCore.ReservedArgs` (`expectGameEpoch`, `expectMapId`, `expectCurrentMapId`).

---

## A. Significant Bugs

### `jawa/mod_settings_fields` bypasses CAMPAIGN profile, canonical-save, type-allowlist, driver-ownership, and deviation-journal guards
- **Location**: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchModSettingsFieldsBatchTools.cs` lines 60–165 (specifically lines 127–148); compare `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchModSettingsFieldTools.cs` lines 146–173, 254–255, 361–376 and `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSafetyCore.cs` lines 103–125.
- **Code evidence**: `jawa/mod_settings_fields` is absent from `JawaBenchSafetyCore.CampaignDenied`. In `ModSettingsFields` lines 127–148:
  ```csharp
  else if (wantSet)
  {
      string err = ResolveSettingsField(settingsType, setField.Trim(), ref instance, ref instanceLooked, out FieldInfo fi, out object target, out string kind);
      ...
      object coerced = CoerceSettingsValue(setValue, fi.FieldType);
      string before = SafeFieldToString(fi.GetValue(target));
      fi.SetValue(target, coerced);
  ```
  `ModSettingsFields` skips all four guards that `ModSettingsField` enforces: `SettingsWriteRefusal` (CAMPAIGN profile check, `JawaBenchDeviations.CanonicalRefusal()`, `JawaBenchSafetyCore.SettingsTypeWritable`, `JawaBenchDeviationCore.FieldRefusal`), `JawaBenchHands.SettingsDriver(driver)`, and `JawaBenchDeviations.ObserveDefault` / `JawaBenchDeviations.ApplySettings`.
- **Concrete failure scenario**: (1) On a canonical world save under the CAMPAIGN profile, any caller can write any `ModSettings` field or any public static field in the AppDomain (such as `Verse.DebugSettings.*` or `JawaBenchArgGuard.*`) via `jawa/mod_settings_fields`. (2) During live TEST runs (`validation_core.py`, `modcheck/suite.py`), settings mutated through `jawa/mod_settings_fields` are never recorded in `JawaBenchDeviations.Record`, so session teardown (`PutBackSettings`) and `jawa/mod_settings_field action=revert` never undo them, leaking settings into subsequent tests.
- **Minimal fix**: In `ModSettingsFields` when `wantSet` is true, check `JawaBenchHands.SettingsDriver`, `JawaBenchDeviationCore.FieldRefusal(fi)`, `JawaBenchCompanionSafety.Effective == Test`, and `JawaBenchDeviations.CanonicalRefusal()`. Note that `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/validation_core.py` lines 185–214 routes `probe_of` (`RimMandrake.FlowWorks.Hose.HoseProbe`, etc.) through `jawa/mod_settings_fields`: enforce `SettingsTypeWritable` OR an explicit TEST-only `*Probe` type check (refusing all other arbitrary AppDomain types), and route `SettingsTypeWritable` writes through `JawaBenchDeviations.ObserveDefault` + `JawaBenchDeviations.ApplySettings` (accepting an optional `string driver = null` parameter).

### `jawa/session action=take` orphans `JawaBenchDeviations.Record.Holder` on the dead driver, silently skipping revert on `close`/`abort` and wedging the process until restart
- **Location**:
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHandsCore.cs` lines 387–405 (`Hands.Take`)
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHands.cs` lines 39–40 (`PutBackSettings`) and lines 90–99 (`Session` cases `"take"`, `"close"`, `"abort"`)
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDeviationCore.cs` lines 107–108, 151–158 (`Record.Apply`, `Record.Revert`)
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchModSettingsFieldTools.cs` line 207 (`SettingsDeviations`)
- **Code evidence**:
  - `Hands.Take` (line 399) overwrites `Cur.Driver = driver;` and resets `Cur.LeaseEnded = false;` without updating or reverting `JawaBenchDeviations.Record`.
  - `JawaBenchHands.Session` line 90 does only `case "take": return More(Core.Take(driver, from));`.
  - On `close`/`abort`, `PutBackSettings()` (lines 39–40) runs:
    ```csharp
    private static string PutBackSettings() => JawaBenchDeviations.Record.Holder == Core.Cur.Driver
        ? JawaBenchDeviations.Revert(Core.Cur.Driver) : null;
    ```
  - After the session closes, `JawaBenchHands.SettingsSessionOpen` is `false`, so `SettingsDeviations` (line 207) calls `JawaBenchDeviations.Revert(null)`.
- **Concrete failure scenario**: Driver A opens a `jawa/session` with an overlay (or modifies a setting / switches a Harmony patch off via `jawa/patch_switch`), setting `Record.Holder = "driverA"`. Driver A crashes before its 600 s lease expires, and the next run recovers the session via `jawa/session(action="take", driver="driverB", from="driverA")` (called in live runs by `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/scene.py` line 955). `Core.Cur.Driver` becomes `"driverB"` while `Record.Holder` stays `"driverA"`. When driver B calls `close` or `abort`, `PutBackSettings()` sees `"driverA" != "driverB"` and silently returns `null` (no revert, no `deviationError`). The overlay settings/unpatched Harmony hooks remain permanently active, and every subsequent `jawa/session(overlay=...)`, `jawa/mod_settings_field(action="set"|"revert")`, or `jawa/patch_switch(action="off"|"on")` fails with `NOT_THE_DRIVER: the deviation record belongs to driverA` until RimWorld is restarted.
- **Minimal fix**: In `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHands.cs` `case "take":`, capture `string prev = Core.Cur?.Driver;` before `var taken = Core.Take(driver, from);`; when `Equals(taken["success"], true)` and `prev != null && JawaBenchDeviations.Record.Holder == prev`, call `JawaBenchDeviations.Revert(prev)` (attaching any error as `taken["deviationError"]`).

### Uncaught `asm.GetTypes()` in `SettingsWriteRefusal` crashes `jawa/mod_settings_field(action="set")` and `jawa/session(action="open", overlay=...)` on mod assemblies with unloaded optional dependencies
- **Location**: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchModSettingsFieldTools.cs` lines 151–155 (called from lines 170, 195, 335, 363).
- **Code evidence**:
  ```csharp
  Assembly asm = settingsType.Assembly;
  bool modAsm = LoadedModManager.RunningMods.Any(m => m.assemblies?.loadedAssemblies?.Contains(asm) == true)
      && asm.GetTypes().Any(t => typeof(ModSettings).IsAssignableFrom(t));
  if (!JawaBenchSafetyCore.SettingsTypeWritable(typeof(ModSettings).IsAssignableFrom(settingsType),
          settingsType.IsAbstract && settingsType.IsSealed, modAsm, settingsType.FullName))
  ```
  This is the only uncaught `.GetTypes()` call in all 194 files in `JawaBench.BridgeTools/`. Worse, `modAsm` runs eagerly even when `typeof(ModSettings).IsAssignableFrom(settingsType)` is already `true` (where `SettingsTypeWritable` does not even need `modAsm`).
- **Concrete failure scenario**: On small-list test runs (which omit optional/soft-dependency mods), any mod DLL that contains a soft-compat class referencing an unloaded mod throws `ReflectionTypeLoadException` from `asm.GetTypes()`. Every `jawa/mod_settings_field(action="set")` and every `jawa/session(action="open", overlay=...)` targeting any settings class in that DLL (even a direct `ModSettings` subclass) crashes with an unhandled `ReflectionTypeLoadException`.
- **Minimal fix**: Compute `bool derives = typeof(ModSettings).IsAssignableFrom(settingsType);` first, only inspect `asm.GetTypes()` when `!derives`, and catch `ReflectionTypeLoadException` falling back to `(rtle.Types ?? Array.Empty<Type>()).Where(t => t != null)`.

### `jawa/rand_trace` begins with `"READ ONLY"` and is omitted from `CampaignDenied` and `ReadActions`, allowing `arm` + `isolate` to bypass both the active scene run lock and the CAMPAIGN profile gate
- **Location**:
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRandTrace.cs` lines 105–153, 257–297
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRunLockCore.cs` lines 39–52, 68–83
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSafetyCore.cs` lines 103–125
- **Code evidence**:
  - `JawaBenchRandTrace.cs` line 260 sets `Description = "READ ONLY for the game (its postfix draws nothing)..."`, so `JawaBenchRunLockCore.DeclaredRead(attr.Description)` returns `true`.
  - `jawa/rand_trace` is not in `JawaBenchRunLockCore.ReadActions`, so `JawaBenchRunLockCore.Passes` returns `true` for all actions (`arm`, `off`, `read`).
  - `jawa/rand_trace` is not in `JawaBenchSafetyCore.CampaignDenied`.
  - `action="arm"` patches `Verse.Rand.Value`, `Verse.Rand.Int`, and `Verse.Rand.Seed` (capturing `StackTrace` per draw while tracing), resets `Counts`/`Ticks`/`State`, and with `isolate="Ns.Type:Method"` patches arbitrary methods with `Rand.PushState()`/`Rand.PopState()` that activate immediately while `State != "off"` (`"waiting"` or `"tracing"`).
- **Concrete failure scenario**: (1) While a `jawa/run_until` or `jawa/scene_slice` run is active, `jawa/rand_trace(action="arm", isolate=...)` or `action="off"` passes the run lock as a read and mutates the live run's RNG stream or wipes active trace buffers. (2) On a canonical save under CAMPAIGN profile, `jawa/rand_trace(action="arm", isolate=...)` is permitted to patch `Verse.Rand` and arbitrary methods.
- **Minimal fix**: Add `["jawa/rand_trace"] = FTestOnly` to `JawaBenchSafetyCore.CampaignDenied`, and add `{ "jawa/rand_trace", new[] { "read" } }` to `JawaBenchRunLockCore.ReadActions` (and remove the leading `"READ ONLY"` prefix from `jawa/rand_trace`'s description).

### `jawa/set_faction_relation` calls `Faction.SetRelationDirect` on goodwill-bearing factions, failing when `kind` is passed alone and logging a red `Log.Error` even when `goodwill` is also passed
- **Location**: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs` lines 6594–6646 (specifically lines 6627–6629); see verified 1.6 engine rule in `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs` lines 3449–3452, 3898–3936.
- **Code evidence**:
  ```csharp
  if (wantKind)
      target.SetRelationDirect(player, parsed, sendLetter,
          "Set by jawa/set_faction_relation for testing.", null);
  ```
  In RimWorld 1.6 `Faction.cs` (documented in `JawaBenchWorldTools.cs` lines 3449–3452), `SetRelationDirect` checks `if (HasGoodwill && other.HasGoodwill) { Log.Error(...); return; }` and exits without changing `kind`.
- **Concrete failure scenario**: Calling `jawa/set_faction_relation(faction="Empire", kind="Hostile")` (the tool's own documented example for aiming raids) emits a red `Log.Error` and leaves `Empire` Neutral (`success=false`). Calling `jawa/set_faction_relation(faction="Empire", kind="Hostile", goodwill=-100)` updates kind via `Notify_GoodwillSituationsChanged` on line 6622, then still executes `SetRelationDirect` on line 6628, injecting a red `Log.Error` into `Player.log` that trips zero-error / `jawa/first_exception` checks.
- **Minimal fix**: Match `JawaBenchWorldTools.cs` lines 3900–3935: call `SetRelationDirect` only when `!target.HasGoodwill || !player.HasGoodwill`; for goodwill pairs, write `rel.kind = parsed` on both records and call `Notify_RelationKindChanged` on both factions (or delegate to the shared helper used by `jawa/faction_relations_set`).

---

## B. Low / No-Impact Findings

- **`jawa/patch_switch action="arm_count"` skips CAMPAIGN/canonical-save and session-driver checks while patching Harmony targets** — `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPatchSwitch.cs` lines 264–300, 171–186. `action="arm_count"` calls `JawaBenchPatchSwitch.Arm(spec)` (`Harmony.Unpatch` + `Harmony.Patch` on both the patch method and the RimWorld original) without calling `SaveRefusal()` or `SettingsDriver(driver)`. Low frequency under CAMPAIGN; fix by gating `arm_count` with `SaveRefusal()` and `SettingsDriver(driver)`.
- **`jawa/job_trace action="arm"` is not gated by CAMPAIGN profile** — `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchJobTrace.cs` lines 113–152 and `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSafetyCore.cs` lines 103–125. `jawa/job_trace` is absent from `CampaignDenied` and performs no internal profile check before Harmony-patching the hot `JobDriver.CurToil` getter. Fix by adding `["jawa/job_trace"] = FTestOnly` to `CampaignDenied` (or checking `Effective == Test` on `arm`).
- **Missing `Enum.IsDefined` after `Enum.TryParse`/`Enum.Parse` in several tools** —
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs` line 5724 (`jawa/list_things`) and `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchBatchReadTools.cs` line 96 (`jawa/list_things_batch`): numeric `group="999"` parses as `(ThingRequestGroup)999` and throws unhandled `IndexOutOfRangeException` inside `map.listerThings.ThingsInGroup(grp)`.
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSceneTick.cs` line 294 (`jawa/scene_slice`): numeric `speed="99"` parses as `(TimeSpeed)99` and writes an invalid `CurTimeSpeed` (unlike `jawa/run_until` in `JawaBenchHands.cs:120` which checks `Enum.IsDefined`).
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchModSettingsFieldTools.cs` line 140 (`CoerceSettingsValue`) and `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHands.cs` line 676 (`OneHopTools.Convert1`): numeric strings outside defined enum members are accepted without `Enum.IsDefined`.
  Low frequency in normal callers (which pass named strings); minimal fix is adding `Enum.IsDefined(...)` checks.
- **`jawa/build_batch` does not validate `stuffDef.IsStuff` before wiping existing structures and spawning** — `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchMapTools.cs` lines 933–938, 1024–1027, 1113. Unlike `jawa/spawn_batch` (`JawaBenchTerrainTools.cs:668–671`), passing a valid non-stuff `ThingDef` (e.g., `stuff="Wall"`) destroys existing things in the footprint and spawns a `DefaultStuffFor(td)` building before `StageReadBack` catches the stuff mismatch and returns `success=false`. Fix by adding `if (!stuffDef.IsStuff) return Fail(...);` at line 938.
- **`jawa/spawn_pawn` leaves `GenSpawn.Spawn(pawn, cell, map)` outside the per-pawn `try/catch`** — `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs` lines 2238–2286. A throwing modded `SpawnSetup` aborts the entire call with an unhandled exception instead of appending an `ok=false` row (losing IDs of earlier spawned pawns when `count > 1`). Fix by moving `GenSpawn.Spawn` inside the `try` block.
- **`jawa/send_letter` lacks a `Find.LetterStack` / `Current.Game` null check and silently falls back on unknown `letterDef`** — `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs` lines 4599–4611. Calling at the main menu throws NRE on `Find.LetterStack.ReceiveLetter`; a typo'd `letterDef` silently becomes `NeutralEvent` instead of failing. Fix by guarding `Find.LetterStack == null` and refusing null `GetNamedSilentFail(letterDef)`.
- **`jawa/settlement_attack` lacks a `Find.WorldObjects == null` guard** — `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGroupTools.cs` line 771. Calling when no world is loaded throws NRE on `Find.WorldObjects.AllWorldObjects`. Fix by adding `if (Find.WorldObjects == null) return Fail("No world loaded.");`.
- **`jawa/drawn_positions` is in `JawaBenchRunLockCore.Reads` even though `autoSettle="on"|"off"` mutates `JawaBenchDrawSettle.On`** — `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchShotSettleTools.cs` line 189 and `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRunLockCore.cs` line 62. Visual-only mutation (no sim state change). Fix by refusing `autoSettle != "keep"` while `JawaBenchSceneTick.LockHolder() != null` or moving the toggle to its own action.
- **`jawa/type_visibility` reads `GenTypes.AllTypes` and `LoadedModManager.RunningMods` off the main thread** — `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTypeVisibilityTools.cs` lines 89–165. Both lists are static after startup so normal `Playing` calls do not race; wrapping in `ctx.MainThread.InvokeAsync` removes any startup/reload race.
- **`VerseHost.TypeOf` fallback ignores `ReflectionOnly` and returns the first AppDomain copy instead of the last** — `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHands.cs` lines 464–477 (compare `ResolveLiveType` in `JawaBenchModSettingsFieldTools.cs:82–85`). Only affects `static:` path targets outside `LoadedModManager.RunningMods` under Prepatcher reloads. Fix by delegating to `JawaBenchTerrainTools.ResolveLiveType`.
- **`JawaBenchStaticCallArgsCore.Coerce` refuses valid `[Flags]` enum combinations** — `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStaticCallArgsCore.cs` lines 40–46. `Enum.IsDefined(pt, e)` returns `false` for combined bitflags (e.g., `"FlagA, FlagB"`). Fix by validating bit-mask membership when `pt.IsDefined(typeof(FlagsAttribute), false)`.
- **`jawa/destroy_batch` reports `"0 cell(s) were off-map"` when `readBack["ok"]` fails with `outOfBounds == 0`** — `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs` lines 1060–1070. If a thing resists destruction (`readBack["ok"] == false`) on an in-bounds rect, the message blames `0 cell(s) were off-map`. Fix by formatting a read-back failure branch when `outOfBounds == 0 && seen.Count > 0`.
