<!-- Source: Work Desktop read-only audit, 2026-12-01 01:45 AM PST, subagent a80f0970-84b8-4aaf-80a9-95f04114a53d (parent 347e25ee-32c3-4c4c-bf8c-10491d828bf8) -->

# Bridge C# Companion Audit: TPS Sampler/Profiler/Watchdog, Probes, Events & Diagnostics

Read-only code review complete for the TPS sampler/profiler/watchdog, stall/alloc probes, event recorder, first-exception, awareness, null-texture, log-autoopen, review-label, and event/safety subsystems in `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/`.

Files audited:
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsSampler.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsProfiler.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsWatchdog.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsWriter.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsMath.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsLifecycle.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsExplained.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsStages.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsSettings.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsInstall.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsTier.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsTierCore.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsTierTools.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHookGuard.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSessionHealth.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStallDump.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStallProbe.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchLoadStallProbe.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchAllocCore.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchAllocProbe.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchEventTools.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHeatEventTools.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSituationalTools.cs` (hosts `JawaBenchEventRecorder`, `jawa/damage_log`, `jawa/thing_lineage`)
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs` (lines 1992-2033, `jawa/drain_log`)
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFirstExceptionCore.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFirstException.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchAwarenessCore.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchAwareness.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchAwarenessTools.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchAwarenessProof.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchNullTextureProbe.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchLogAutoOpenSuppress.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchReviewLabels.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchInit.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSafetyCore.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCompanionSafety.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRunLockCore.cs`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchArgGuard.cs`

---

## A. Significant bugs

### Stale `JawaBenchCompanionSafety.CurrentPolicy` and 2 s cache bypass CAMPAIGN gating on game load (breaks `TpsTier` auto-disarm, `AwarenessGenerationHook`, and denied tools)
- **Paths & lines**:
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCompanionSafety.cs` lines 72, 85-110
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsSampler.cs` lines 461-488, 880-891
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchAwareness.cs` lines 127-132, 337
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsTier.cs` lines 135-140
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSafetyCore.cs` lines 216-220, 256-259
- **Code evidence**:
  - `JawaBenchCompanionSafety.CurrentPolicy` (`JawaBenchCompanionSafety.cs:72`) is only refreshed inside `Effective()` (`JawaBenchCompanionSafety.cs:105`), which caches its result for 2.0 s (`if (now - _readAt >= 2.0)`, line 90) without keying on `Current.Game` or `Life.SaveName`.
  - At startup in `JawaBenchTpsTools()` (`JawaBenchTpsSampler.cs:882-891`), `Current.Game` is `null` (main menu). `JawaBenchTpsSampler.Install` calls `PolicyNow()` -> `LoadedSave` returns `""` (`JawaBenchSafetyCore.cs:259`) -> `S.Effective` returns `Test` (`JawaBenchSafetyCore.cs:219`) whenever `companion_profile.json` is absent or `"test"`. `CurrentPolicy` is set to `TestPolicy` (`AwarenessGenerationHook = true`, `WildSpawnerBlock = true`, `DenyCampaignFamilies = false`).
  - `JawaBenchAwareness.Install` (`JawaBenchTpsSampler.cs:886`) reads `PolicyNow()` (`JawaBenchAwareness.cs:127`) during that same main-menu registration, gets `TestPolicy`, and if `awareness_settings.json` sets `install.generation-early: true`, patches `PawnGenerator.GeneratePawn` even when no `companion_profile.json` exists.
  - When a canonical campaign save later loads, `JawaBenchTpsSampler.RootPrefix` (`JawaBenchTpsSampler.cs:461-488`) enters `Event.Game` and updates `Life.SaveName`, but **never calls `JawaBenchCompanionSafety.Effective(...)` or invalidates `_readAt`**.
- **Concrete failure scenarios**:
  1. An agent arms `jawa/telemetry_tier tier=test` or `jawa/awareness action=arm` on a test game, then a canonical save is loaded (via RimWorld UI or `rimworld/*`, which are not gated by `JawaBenchCompanionSafety`). Because no `jawa/*` tool runs, `CurrentPolicy` stays `TestPolicy` indefinitely. `JawaBenchTpsTier.Frame` (`JawaBenchTpsTier.cs:139-140`) never sees `Campaign` and **never auto-disarms** (leaving 1 s windows, histogram, flight ring, `Verse.Log` hooks, and bridge occupancy hooks active on the canonical save for up to 60-240 min), and `JawaBenchAwareness.GenPre` (`JawaBenchAwareness.cs:337`) keeps running on every `GeneratePawn` call.
  2. Even when a `jawa/*` tool IS called within 2.0 s after a canonical save enters `Playing` (following a prior `jawa/*` call on the menu or a non-canonical save), `Effective()` hits the `_readAt` cache and lets a `CampaignDenied` tool (e.g. `jawa/static_call`, `jawa/debug_actions`, `jawa/hot_reload_defs`) execute on the canonical save.
- **Minimal fix**:
  - In `JawaBenchCompanionSafety`, track the `Game` identity (`WeakReference`) and `SaveName` alongside `_readAt`, bypassing the 2 s cache whenever either changes; expose an `InvalidateAndRefresh()` method and call it from `JawaBenchTpsSampler.RootPrefix` on every `ev != JawaBenchTpsLifecycle.Event.None`.
  - In `JawaBenchAwareness.Install`, do not allow `install.generation-early` unless `companion_profile.json` explicitly declares `"test"` (not merely because `Current.Game == null` at the menu).

### Strong-reference memory leaks of `Map` and `Game` across reloads (`JawaBenchReviewLabels`, `JawaBenchAwarenessCore`, `JawaBenchTpsSampler`/`JawaBenchTpsLifecycle`)
- **Paths & lines**:
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchReviewLabels.cs` lines 47, 63, 103, 164, 169-178, 227
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchAwarenessCore.cs` lines 326, 338-351
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsSampler.cs` lines 87, 448
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsLifecycle.cs` lines 19, 51-65
- **Code evidence**:
  - `JawaBenchReviewLabelDrawer.Install()` runs unconditionally at startup (`JawaBenchInit.cs:155`), hooking `GameDataSaveLoader.LoadGame`. On every in-game load, `LoadPrefix` sets `_mapAtLoad = Find.CurrentMap;` (`JawaBenchReviewLabels.cs:164`). When the new map arrives, `TryPendingSidecar()` sets `PendingSave = null;` (line 175) and **never clears `_mapAtLoad`**.
  - `JawaReviewLabel.Game` (`JawaBenchReviewLabels.cs:47, 103`) holds a strong `Game` reference; `Labels` is only cleared in `LoadPrefix`, never on menu return or new game (`Postfix` line 227 only skips mismatched entries).
  - `JawaBenchAwarenessCore.Recorder.GameKey` (`JawaBenchAwarenessCore.cs:326`) is a strong `object` reference to `Game`, and `EpochFor(null)` (`line 342: if (game == null) return Epoch;`) never clears it when returning to the main menu.
  - `JawaBenchTpsSampler._game` (`JawaBenchTpsSampler.cs:87`) and `JawaBenchTpsLifecycle._game` (`JawaBenchTpsLifecycle.cs:19`) are strong `Game` references; if `JawaBenchTpsSampler` ever faults (`RuntimeError != null`), `RootPrefix` exits at line 448 and pins that `Game` forever, and during any in-game reload both hold the old `Game` until the new game reaches `Playing`.
- **Concrete failure scenario**: On every in-game save reload (even with zero review labels ever placed), `_mapAtLoad` keeps the entire previous `Map` (grids, things, pawns, meshes, and transitively its `World`/`Game`) pinned in the Mono heap for the entire duration of the newly loaded game, bloating memory across test/reload cycles.
- **Minimal fix**: Clear `_mapAtLoad = null;` in `TryPendingSidecar()` (or store `WeakReference` for `_mapAtLoad`, `Recorder.GameKey`, and `JawaBenchTpsLifecycle._game` as `JawaBenchSafetyCore.GameEpochs` already does), store `int GameEpoch` on `JawaReviewLabel` instead of `Game` (purging stale entries in `Postfix`), and null `JawaBenchTpsSampler._game` in `Fail()`.

### `jawa/load_stall_probe` `topThreads` always returns empty `[]` silently on Unity Mono
- **Paths & lines**:
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchLoadStallProbe.cs` lines 182-203
  - Compare `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStallDump.cs` lines 196-242
- **Code evidence**:
  - `LoadStallProbe` iterates `foreach (System.Diagnostics.ProcessThread pt in System.Diagnostics.Process.GetCurrentProcess().Threads)` (`JawaBenchLoadStallProbe.cs:185`) and swallows all exceptions in `catch { }` (line 198).
  - As measured and documented in `JawaBenchStallDump.cs:196-198` in the same assembly: Unity Mono's `Process.Threads` returns `new ProcessThread[n]` filled with `null` entries. Every `pt.Id` throws `NullReferenceException`, swallowed silently by `catch { }`, returning `topThreads: []` with zero `fieldErrors`.
- **Concrete failure scenario**: Calling `jawa/load_stall_probe` during a cold-load stall always returns `topThreads: []` with no error, completely blinding the spinning-thread CPU diff diagnostic promised by the tool description.
- **Minimal fix**: Make `JawaBenchStallDump.NativeThreads()` (Toolhelp32 + `GetThreadTimes`) `internal` and call it from `LoadStallProbe`, or record an explicit `fieldErrors` entry when `ProcessThread` entries are null.

### `JawaBenchEventRecorder` (`jawa/damage_log` and `jawa/thing_lineage`) never resets or scopes events across game reloads
- **Paths & lines**:
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSituationalTools.cs` lines 138-144, 333-551, 1095-1173, 1219-1316
- **Code evidence**:
  - `JawaBenchEventRecorder.Damage` and `JawaBenchEventRecorder.Lineage` (`JawaBenchSituationalTools.cs:142-143`) are process-lifetime rings with no `gameEpoch` field and no game-change reset (unlike `JawaBenchAwarenessCore.Recorder` and `JawaBenchTpsLifecycle`).
  - `jawa/thing_lineage` has no `clear` action at all.
- **Concrete failure scenario**: Run 1 on save X (ticks 1000-1500) damages/kills `Human12` and destroys `Steel42`. Run 2 reloads save X (starting again at tick 1000 with identical `ThingID`s). Calling `jawa/damage_log thingId=Human12 sinceTick=1000` or `jawa/thing_lineage ids=Steel42` returns Run 1's events mixed with Run 2's, falsely reporting damage/kills/destroys from the prior reload as if they occurred in Run 2.
- **Minimal fix**: Check `JawaBenchCompanionSafety.Epochs.For(Current.Game)` in `JawaBenchEventRecorder` (clearing `Damage` and `Lineage` when the game epoch changes) and include `epoch` in both tools' responses.

### `jawa/drain_log` enumerates `Verse.Log.Messages` without `Verse.Log.logLock` (and without `try/catch`)
- **Paths & lines**:
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs` lines 2000-2033 (line 2012: `var msgs = Log.Messages.ToList();`)
  - Compare `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSessionHealth.cs` lines 34, 133-171 (acquires `Verse.Log.logLock` before iterating `Log.Messages`)
  - Also `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFirstException.cs` line 50 (same unlocked `Log.Messages` iteration, though wrapped in `try/catch`)
- **Code evidence**:
  - `Verse.Log.Messages` exposes the underlying `Queue<LogMessage>` that `Verse.Log.Error`/`Warning`/`Message` mutate under `Verse.Log.logLock` from any thread. `DrainLog` calls `Log.Messages.ToList()` directly on line 2012 without acquiring `logLock` and with no `try/catch`.
  - *(Note on `JawaBenchRunLockCore.Reads`)*: Verified directly that `jawa/drain_log` does **NOT** clear or drain `Log.Messages` — despite its name, it is strictly read-only, so its entry in `JawaBenchRunLockCore.Reads` (`JawaBenchRunLockCore.cs:63`) is accurate.
- **Concrete failure scenario**: If any worker thread (async loader, mod background thread, etc.) calls `Verse.Log.*` while `jawa/drain_log` executes `Log.Messages.ToList()`, `Queue<T>.Enumerator` throws an unhandled `InvalidOperationException: Collection was modified`, failing the bridge call.
- **Minimal fix**: Snapshot `Log.Messages.ToList()` under `Verse.Log`'s private `logLock` (via `Monitor.TryEnter(gate, 50)`, matching `JawaBenchSessionHealth.Scan`).

### `JawaBenchNullTextureProbe` is armed unconditionally (even in CAMPAIGN) and captures a full `StackTrace` on every single null `GUI.DrawTexture` call with no rate limit
- **Paths & lines**:
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchInit.cs` line 146
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchNullTextureProbe.cs` lines 55, 129-150, 234-259
- **Code evidence**:
  - `JawaBenchInit.Announce()` installs a Harmony prefix on Unity's 12-argument `GUI.DrawTexture` funnel unconditionally at startup, with `Armed = true` (line 55), bypassing `JawaBenchCompanionSafety` policy.
  - On every Repaint call with `image == null`, `Record()` (`JawaBenchNullTextureProbe.cs:236`) executes `WalkStack(out var caller)` (`new StackTrace(1, false).GetFrames()` + frame reflection + string allocations) **before** checking `ByStack.Count >= MaxStacks` (line 248) and with no total-call or per-second rate cap.
- **Concrete failure scenario**: When a mod floods null textures to `GUI.DrawTexture` (the file's header documents 19,519 calls in a single load), `Record()` captures 19,519 managed `StackTrace`s on the main thread during `OnGUI` Repaint — amplifying a warning flood into multi-second main-thread UI stalls, even in CAMPAIGN profile.
- **Minimal fix**: Default `Armed = false` in CAMPAIGN (or only install on demand / in TEST), and rate-limit or stop calling `WalkStack()` once `NullCalls` exceeds a per-second/total budget (still incrementing `NullCalls`).

### `jawa/fire_raid` omits `JawaBenchAwareness.BridgeBegin("jawa/fire_raid")`
- **Paths & lines**:
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchEventTools.cs` lines 627-629
  - Compare `JawaBenchTerrainTools.cs:4539` (`jawa/fire_incident`), `JawaBenchGroupTools.cs:352` (`jawa/raid_shape_fire`), `JawaBenchSimTools.cs:441` (`jawa/incident_schedule`), `JawaBenchTerrainTools.cs:2202` (`jawa/spawn_pawn`)
- **Code evidence**: `FireRaid` invokes `incident.Worker.TryExecute(parms)` directly at line 628 without `JawaBenchAwareness.BridgeBegin` / `BridgeEnd`.
- **Concrete failure scenario**: Raids fired via `jawa/fire_raid` appear in `jawa/incident_journal` without a `bridge:jawa/fire_raid` root context, and all generated/spawned raiders report `ourInvolvement: "unknown"` instead of `"confirmedIndirectAction"` in `jawa/pawn_origin` and `jawa/thing_explain`.
- **Minimal fix**: Wrap `incident.Worker.TryExecute(parms)` in `var aw = JawaBenchAwareness.BridgeBegin("jawa/fire_raid"); try { ... } finally { JawaBenchAwareness.BridgeEnd(aw); }`.

---

## B. Low / No-impact findings

### `JawaBenchTpsWriter.Prune` `MetaRe` does not match `stall_<session>_<NN>.json`
- **Path & lines**: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsWriter.cs` lines 447, 462-497
- **Evidence**: Line 447 passes `"stall_*.json"` to `Prune`, but `MetaRe` (line 463) is `^(?:hb|session)_([0-9a-f]+)\.json$`. Stall dumps fall through to line 479 (`"file:" + files[i].Name`), making `active[i] = false` and `pinned[i] = false` even for the live session's own stall dumps.
- **Scenario & impact**: Live session's stall dumps are unpinned and unbundled from their session, so they can be pruned if the session runs > 7 days or `tps/` exceeds 256 MB with no older inactive sessions. Low frequency.
- **Minimal fix**: Change `MetaRe` to `^(?:hb|session|stall)_([0-9a-f]+)(?:_\d+)?\.json$`.

### `JawaBenchTpsProfiler` violates thread-check-first on `TlPre`/`TlFin` and non-atomic `Stages.CountSkip()`
- **Path & lines**: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsProfiler.cs` lines 157, 184, 211-229
- **Evidence**: `TlPre` runs `TlCat(__instance)` and `JawaBenchStallProbe.Enter(__instance, Find.TickManager.TicksGame)` before `Begin` checks `OnMain()`. `TlFin` calls `JawaBenchStallProbe.Leave()` unconditionally even if `TlPre` was rejected or nested. `Begin` (line 157) and `TickPre` (line 184) call `Stages.CountSkip()` (`_skipped++`, non-atomic) from foreign threads on rejection.
- **Scenario & impact**: Only triggers if a mod calls `TickList.Tick` / `DoSingleTick` off the main thread or recursively; vanilla calls these only on the main thread non-recursively.
- **Minimal fix**: Check `OnMain()` before `TlCat` / `JawaBenchStallProbe.Enter`, gate `Leave()` on `__state.Valid`, and make `JawaBenchTpsStages._skipped` `Interlocked`.

### `JawaBenchFirstExceptionCore.Tap.Note` leaves `Repeats == 1` on `firstError` and on cross-window `window.firstException`
- **Path & lines**: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFirstExceptionCore.cs` lines 59-80
- **Evidence**: `_byKey` only stores exceptions inserted when `keep == true` (line 77). Plain errors (`isEx == false`) are never added to `_byKey`, so `_sErr.Repeats` and `_wErr.Repeats` stay `1`. If Window 1 already kept key `K` in `_byKey`, Window 2's `_wEx` is a new `Entry` not stored in `_byKey`, so `window.firstException.repeats` stays `1` while `session.firstException.repeats` increments.
- **Scenario & impact**: Misleading `repeats: 1` on those entry objects during an error/exception storm (window/session aggregate counters `exceptions` / `errors` remain accurate).
- **Minimal fix**: Also increment `_wEx.Repeats` / `_wErr.Repeats` / `_sErr.Repeats` when `key` matches those slots (when distinct from `known`).

### Mixed `Interlocked` and non-atomic increments in `JawaBenchTpsTier` (`ExcFileDropped`, `Dumps`, `DumpErrors`)
- **Path & lines**: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsTier.cs` lines 205, 215, 328, 336
- **Evidence**: Line 328 increments `ExcFileDropped` via `Interlocked.Increment` on logging threads, while line 336 uses non-atomic `ExcFileDropped++` on the writer thread. `Dumps++` and `DumpErrors++` are plain increments on the writer thread read on the main thread.
- **Scenario & impact**: Rare lost increment on diagnostic counters when `exc_*.jsonl` hits its 64 MB cap concurrently with a full writer side queue.
- **Minimal fix**: Use `Interlocked.Increment` on lines 205, 215, and 336.

### `JawaBenchTpsTierCore.WriteFlightFile` leaves orphaned `.jsonl.gz.tmp` files on IO failure
- **Path & lines**: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsTierCore.cs` lines 484-504, 527
- **Evidence**: Writes to `path + ".tmp"` with no `catch` cleanup; `EnforceFlightCap` only matches `"flight_*.jsonl.gz"`.
- **Scenario & impact**: Disk-full or write failure leaves a `.tmp` file behind indefinitely. Low frequency.
- **Minimal fix**: Delete `tmp` in a `catch` block and rethrow.

### `JawaBenchAwarenessTools.IncidentJournal` reads `Incidents.Snapshot()` without `lock (AW.Rec.Gate)`, and `PawnOrigin`/`ThingExplain` NRE on `Find.Maps == null`
- **Path & lines**: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchAwarenessTools.cs` lines 162, 171, 241-242, 253, 290
- **Evidence**: `IncidentJournal` calls `AW.Rec.Incidents.Snapshot()` and reads `Overwritten` without locking `AW.Rec.Gate` (even though `JawaBenchAwareness` accepts foreign-thread hooks and locks `Gate` on writes and in `AwarenessStatus`). `AllPawnsEverywhere()` (line 253) and `ThingExplain` (line 290) enumerate `Find.Maps` without a null check (`Find.Maps` is null when `Current.Game == null`).
- **Scenario & impact**: Unlocked race only if a foreign thread executes an incident concurrently with `jawa/incident_journal`; NRE only if `jawa/pawn_origin ids=...` or `jawa/thing_explain id=...` is called at the main menu.
- **Minimal fix**: Lock `AW.Rec.Gate` around `Snapshot()`/counter reads; guard `Find.Maps` against null.

### `JawaBenchAllocProbe` minor issues (stale `"running"` status after expiry, `GC.Collect` overload double-counting, ungated `calibrate` in CAMPAIGN)
- **Path & lines**: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchAllocProbe.cs` lines 86, 94-135, 216-221, 400, 442
- **Evidence**:
  - Line 442 returns `Running ? "running" : Status`; if TTL expires while `Live()` hasn't run (paused/menu), `Running` is `false` while `Status` is still `"running"`.
  - Lines 216-221 patch every `GC.Collect` overload; chained overloads (`Collect()` -> `Collect(int)` -> `Collect(int, GCCollectionMode)`) invoke `CollectPre` multiple times, overcounting `_explicitCalls` and walking `StackTrace` repeatedly.
  - `jawa/alloc_probe` is not in `JawaBenchSafetyCore.CampaignDenied`; `action=start` checks `PolicyNow()`, but `action=calibrate` runs in CAMPAIGN (~180 MB allocation + ~45 ms spin on main thread).
- **Scenario & impact**: Minor cosmetic status inaccuracy and calibration churn only if explicitly invoked.
- **Minimal fix**: Return `Running ? "running" : (_on ? "expired" : Status)` in `Report()`; guard `CollectPre` with a `[ThreadStatic]` depth counter; gate `calibrate` in CAMPAIGN if unwanted.

### `JawaBenchTpsLifecycle.OnFrame` writes `_game` before `SaveName`/`SaveUnknown`
- **Path & lines**: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsLifecycle.cs` lines 68-73
- **Evidence**: `_game = game;` (line 68) executes before `SaveName` (line 72) and `SaveUnknown` (line 73). If `JawaBenchCompanionSafety.LoadedSave` ran off the main thread in that window, `Tracks(game)` could return `true` while reading the old game's `SaveName`. (In practice RimBridgeServer runs tools on the main thread via `RimBridgeAsyncScheduler.Pump`, so low likelihood.)
- **Minimal fix**: Set `SaveName` and `SaveUnknown` before assigning `_game = game` (or lock `OnFrame`/`Tracks`).

### Minor unlocked reads / non-volatile flags (`JawaBenchTpsSampler._streakMono`, `JawaBenchLogAutoOpenSuppress.Suppressed`)
- **Paths & lines**:
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsSampler.cs` lines 722, 800, 851 (`_streakMono` written under `Gate`, read outside `Gate`)
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchLogAutoOpenSuppress.cs` lines 51, 108, 162 (`Suppressed` non-volatile)
- **Minimal fix**: Capture `_streakMono` inside `lock (Gate)` at line 800; mark `Suppressed` `volatile`.

### Minor `JawaBenchRunLockCore` / `CampaignDenied` classification discrepancies
- **Path & lines**: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRunLockCore.cs` lines 43, 63; `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchLogAutoOpenSuppress.cs` line 172
- **Evidence**: `jawa/damage_log` `action=status` is pure read-only (`JawaBenchSituationalTools.cs:1139`) but omitted from `ReadActions["jawa/damage_log"]` (only `"read"` allowed). `jawa/telemetry_mark` is in `Reads` even though `dump=true` consumes the 30 s flight-dump rate limit (`JawaBenchTpsTierTools.cs:62`). `jawa/log_autoopen_suppress action=testerror` raises a real `Log.Error` (which can pause the game under `DebugSettings.pauseOnError`) and is not campaign-gated.
- **Minimal fix**: Add `"status"` to `ReadActions["jawa/damage_log"]`; optionally gate `testerror` in campaign.

### Verified non-bugs (checked explicitly)
- **`JawaBenchTpsTools()` constructor vs `JawaBenchInit.Announce()` race**: No race — the CLR runs the module initializer (`JawaBenchInit.Announce()`) synchronously to completion before the first instruction of `JawaBenchTpsTools..ctor()`, and duplicated installers (`ArgGuard`, `LogAutoOpenSuppress`) are idempotent under `lock (Gate)`. (The real startup defect is the menu-time `TestPolicy` / stale `CurrentPolicy` bug reported in Section A.)
- **`jawa/drain_log` mutating state**: Does NOT drain/clear `Verse.Log.Messages`; strictly read-only.
- **`JawaBenchTpsWatchdog` timing math**: `W.Clock.ElapsedTicks / (double)Stopwatch.Frequency` is unit-correct (both use `Stopwatch.Frequency`).
