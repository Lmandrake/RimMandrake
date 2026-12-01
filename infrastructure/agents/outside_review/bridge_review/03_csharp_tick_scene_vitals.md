<!-- Source: Work Desktop read-only audit, 2026-12-01 01:45 AM PST, subagent 6324c182-8e3c-4cba-bb09-0f059445c16f (parent 347e25ee-32c3-4c4c-bf8c-10491d828bf8) -->

# Bridge C# Companion Code Review: Ticking, Scene Runner, Vitals, Wait, Calm Profile & Hook-Guard/Patch-Switch

Audited files in `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/`:
- `JawaBenchSceneTick.cs`, `JawaBenchSceneTickCore.cs`, `JawaBenchRunLockCore.cs`
- `JawaBenchSceneRunnerTools.cs`, `JawaBenchSceneRunnerCore.cs`
- `JawaBenchVitals.cs`, `JawaBenchVitalsCore.cs`, `JawaBenchVitalsTools.cs`
- `JawaBenchWait.cs`, `JawaBenchWaitCore.cs`
- `JawaBenchCalm.cs`, `JawaBenchCalmCore.cs`, `JawaBenchCalmProfile.cs`, `JawaBenchCalmProfileCore.cs`, `JawaBenchQuietSiteTools.cs`, `JawaBenchDeviations.cs`, `JawaBenchDeviationCore.cs`
- `JawaBenchHookGuard.cs`, `JawaBenchModHooks.cs`, `JawaBenchModHooksCore.cs`, `JawaBenchPatchSwitch.cs`, `JawaBenchPatchSwitchCore.cs`, `JawaBenchGates.cs`, `JawaBenchGatesCore.cs`, `JawaBenchTapFixtureTools.cs` (plus cross-checked `JawaBenchCompanionSafety.cs`, `JawaBenchHands.cs`, `JawaBenchAwareness.cs`, `JawaBenchCondCore.cs`, `JawaBenchWorld.cs`, `JawaBenchWorldCore.cs`, `JawaBenchCastCore.cs`, `JawaBenchRandTrace.cs`).

---

## A. Significant Bugs

### `CALM_PROFILE_CLEAR_SITE_IGNORES_KEEP_LISTS` — `ClearSite` runs before `Watch()` parses `_keepDefs` / `_keepIds`
- **Location:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalmProfile.cs`, lines 56–64, 85–87, 91–102, 120, 238–265.
- **Evidence:**
  - `Arm()` (line 61) calls `S.Arm(p, Current.Game, Campaign(), Now, (c, r) => Apply(c, r, map, p, minutes))` and only calls `Watch(map, p)` on line 62 **after** `S.Arm` returns. `Rearm()` (lines 85–87) has the same order.
  - `Watch(map, p)` (lines 98–99) is the only place `_keepDefs` and `_keepIds` are populated from `p.KeepDefs` and `p.KeepIds`.
  - `ClearSite(r, map)` (lines 241–265) executes **inside** `S.Arm` / `S.Rearm` (via `Apply` line 120) and filters hostiles, predators, threat structures, and conditions using `Kept(x)` (`_keepIds`, `_keepDefs`) and `!_keepDefs.Contains(...)`.
  - Additionally, line 255 checks `x.ForcedWeather()?.defName == _weatherWant`, where `_weatherWant` is never reset before `S.Arm`; if `"weather"` is excepted, `_weatherWant` retains the previous arm's weather.
- **Failure scenario:** Any `jawa/calm_profile action=arm` with `clear=true` and `keepDefs`/`keepIds` destroys the exact pawns, structures, and game conditions the caller asked to keep on the first arm (both sets empty), or uses stale keep sets from an earlier profile on subsequent arms.
- **Minimal fix:** Reset `_weatherWant = null` and parse `_keepDefs` and `_keepIds` from `p` *before* calling `S.Arm(...)` / `S.Rearm(...)` (or pass parsed sets directly to `ClearSite`).

### `RUN_LOCK_BYPASS_WITHOUT_UNTIL` — `jawa/safe_advance` and `jawa/run_scenes` bypass mutual exclusion when `until` is empty
- **Location:**
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitalsTools.cs`, lines 215–259
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSceneRunnerTools.cs`, lines 102–142
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRunLockCore.cs`, lines 101–108
- **Evidence:**
  - `JawaBenchRunLockCore.RefuseArm(liveId, liveStage, advanceRunning, stepOwner, caller)` enforces one active runner across `SceneRun` (`Cur`), `safe_advance`, and `StepOwner` (`run_scenes`).
  - `SafeAdvance` (`JawaBenchVitalsTools.cs:218, 234–238`) only checks `SA.Cur != null && SA.Cur.State == "running"` and only calls `JawaBenchSceneTick.MakeStep(...)` (which checks `JawaBenchHands.Busy` and `RefuseArm`) when `!string.IsNullOrWhiteSpace(until)`.
  - `RunScenes` (`JawaBenchSceneRunnerTools.cs:132–139`) only calls `MakeStep(...)` when `stopWhen.Trim().Length > 0`; otherwise it only checks `JawaBenchSceneTick.StepOwner != null`, never checking `JawaBenchSafeAdvance.Cur` or `JawaBenchHands.Busy`.
  - When neither sets `JawaBenchSceneTick.Cur`, `LockHolder()` is `null`, so `JawaBenchCompanionSafety.Check` allows both through.
- **Failure scenario:** `jawa/safe_advance` (without `until`) and `jawa/run_scenes` (without `until`) can start concurrently on the same map, both invoking `Find.TickManager.DoSingleTick()` every frame, clobbering each other's tick counts and mutating plots mid-advance. Either can also step ticks and modify the map while a `jawa/session` is open between `run_until` calls.
- **Minimal fix:** Check `JawaBenchHands.Busy` and `JawaBenchRunLockCore.RefuseArm(JawaBenchSceneTick.Cur?.Id, JawaBenchSceneTick.Cur?.Stage, SA.Cur != null && SA.Cur.State == "running", JawaBenchSceneTick.StepOwner, caller)` unconditionally in both `SafeAdvance` (`action=start`) and `RunScenes`, before checking `until`.

### `SCENE_RUNNER_UNTIL_DROPS_FAILURE_ON_FULL_TICKS` — `jawa/run_scenes` silently drops `shortWhy` and returns `PASS`
- **Location:**
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSceneRunnerTools.cs`, lines 302–314, 338
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSceneRunnerCore.cs`, lines 286–296
- **Evidence:**
  - `JawaBenchSceneRunnerTools.cs:311–313`:
    ```csharp
    if (cond.Stage != "closed" && shortWhy == null) shortWhy = "run " + cond.Id + " did not close (the game is not drawing, or its writer is stuck)";
    if (cond.State == "hit" || cond.State == "done") want = stepped;
    else if (shortWhy == null) shortWhy = "the condition run ended as " + cond.State + (cond.Why == null ? "" : ": " + cond.Why);
    ```
  - Line 338 feeds `shortWhy` solely to `SR.ShortAdvance(sceneRows, stepped, want, shortWhy)`.
  - `SR.ShortAdvance` (`JawaBenchSceneRunnerCore.cs:288`) starts with `if (stepped >= wanted) return rows;`, ignoring `why` whenever `stepped == want`.
- **Failure scenario:** (1) `until` hits on tick 50 (`cond.State == "hit"`), `cond` fails to close within 75 s (`cond.Stage != "closed"`), line 311 sets `shortWhy`, and line 312 immediately sets `want = stepped` (50) — `ShortAdvance` sees `50 >= 50`, drops `shortWhy`, and reports `PASS` while leaking the unclosed `SceneRun` lock. (2) `until` fails (`unknown`, `error`, `budget`, `aborted`) on the final tick (`stepped == want`) — line 313 sets `shortWhy`, `ShortAdvance` sees `stepped >= want` and silently drops it, reporting `PASS`.
- **Minimal fix:** Only set `want = stepped` when `cond.Stage == "closed" && (cond.State == "hit" || cond.State == "done") && shortWhy == null`; and degrade rows to `UNMEASURED` whenever `shortWhy != null || stepped < wanted`.

### `VITALS_ARM_NULL_ROW_LEAKS_STATE` — `JawaBenchVitals.Arm` treats `row == null` as a renewal (`null == null`)
- **Location:**
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitals.cs`, lines 110–122
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitalsTools.cs`, lines 42, 243
- **Evidence:**
  - `JawaBenchVitals.cs:110`: `bool renew = Armed && Row == row;`
  - `JawaBenchVitalsTools.cs:243` auto-arms vitals from `safe_advance` with `row = null`; `jawa/vitals action=arm` defaults `row = null` (line 42).
  - In C#, `(string)null == (string)null` evaluates to `true`, so `if (!renew)` (lines 115–122) is skipped.
- **Failure scenario:** A `safe_advance` auto-arms vitals (`Row = null`) and latches a disturbance (`Latch.First`, `Tombs`, `Prev`, `_threats`, `_specimenLost`). A subsequent test explicitly calls `jawa/vitals action=arm` omitting `row` expecting a clean window, but `renew == true` skips clearing `Latch`, `Clock`, `Modals`, `Prev`, `_threats`, `Tombs`, and `_specimenLost`, leaking the previous run's triggers and history into the new test.
- **Minimal fix:** Change `JawaBenchVitals.cs:110` to `bool renew = Armed && !string.IsNullOrEmpty(row) && Row == row;`.

### `WAIT_SYNTHETIC_ELAPSED_TIMEOUT_DRIFT` — `WaitForGameTicks` uses synthetic `elapsedMs += pollMs` instead of wall time
- **Location:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWait.cs`, lines 27, 35, 38, 41.
- **Evidence:**
  - `var elapsedMs = 0;` ... `var timedOut = polls > 0 && (clock?.ElapsedMilliseconds ?? elapsedMs) >= timeoutSeconds * 1000;` ... `elapsedMs += pollMs;`
  - Nearly all callers (`JawaBenchTerrainTools.cs:3364`, `JawaBenchZoneTools.cs:543`, `JawaBenchMapCompTiming.cs:160`, `JawaBenchJobTools.cs:1063, 1321`, `JawaBenchAbilityTools.cs:769, 1064`) pass `clock = null`.
  - Even when `clock != null`, line 38 still returns synthetic `elapsedMs` (`polls * pollMs`). Also `timeoutSeconds * 1000` is 32-bit `int` multiplication.
- **Failure scenario:** Under heavy mod lists or slow frames where each `ctx.MainThread.InvokeAsync` takes 500–2000 ms, each iteration takes 600–2100 ms of real time while adding only `pollMs` (100 ms) to `elapsedMs`. A `timeoutSeconds = 10` wait stretches to 60–210+ real seconds, exceeding RPC deadlines and delaying `CurTimeSpeed` restoration in callers (e.g., `JawaBenchAbilityTools.cs:775`).
- **Minimal fix:** Use `var sw = clock ?? Stopwatch.StartNew();`, compare `sw.ElapsedMilliseconds >= (long)timeoutSeconds * 1000L`, and return `(int)sw.ElapsedMilliseconds`.

### `SAFE_ADVANCE_CUR_RACE_AND_ZERO_TIMEOUT_CAP` — `SafeAdvance` reads non-volatile `SA.Cur` off main thread and `timeoutMs = 0` caps `MaxWallS` at 60 s
- **Location:**
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitalsTools.cs`, lines 214, 250, 260–266
  - `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitals.cs`, line 806
- **Evidence:**
  - `JawaBenchVitals.cs:806`: `internal static Run Cur;` (non-volatile).
  - `JawaBenchVitalsTools.cs:261–263`: despite the comment referencing GPT c06.F10, `var run = SA.Cur;` executes **after** `await ctx.MainThread.InvokeAsync(...)` returns to the thread-pool thread.
  - `JawaBenchVitalsTools.cs:250`: `MaxWallS = Math.Max(60, timeoutMs / 1000.0 * 4)`. Line 214 documents `timeoutMs = 0` as fire-and-forget (`"start and return at once; poll action=status"`), yet `timeoutMs = 0` silently lowers `MaxWallS` from 1200 s (at default `timeoutMs = 300000`) down to 60 s.
- **Failure scenario:** (1) An advance that ends immediately (`until` true at arm on line 257, or `ticks = 1`) followed by another `safe_advance` start before line 263 resumes causes the first call to read and wait on the second call's `SA.Cur`. (2) A long fire-and-forget advance (`timeoutMs = 0`, `timeException = true`) unexpectedly aborts at 60 wall seconds (`"exceeded 60 s wall"`).
- **Minimal fix:** Capture `SA.Run run = null;` and assign `run = SA.Cur;` *inside* the main-thread lambda; mark `SA.Cur` `volatile`; compute `MaxWallS = timeoutMs == 0 ? 1200 : Math.Max(60, timeoutMs / 1000.0 * 4)`.

### `SCENE_RUNNER_STEPOWNER_RELEASE_OFFTHREAD_READ_AND_CANCEL_HANG` — `StepOwner` freed before `SuiteEnd`, `TicksGameSafe()` off main thread, and `SceneDispatch` ignores cancellation
- **Location:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSceneRunnerTools.cs`, lines 174–202, 384.
- **Evidence:**
  - Line 176 clears `JawaBenchSceneTick.StepOwner = null;` **before** `await ctx.MainThread.InvokeAsync(...)` runs `run.end` (`SuiteEnd`, lines 180–185).
  - Line 189 -> line 384 calls `TicksGameSafe()` (`Current.Game != null && Find.TickManager != null ? Find.TickManager.TicksGame : -1`) on the thread-pool continuation after `await`, off the Unity main thread.
  - Line 199: `SceneDispatch` awaits `Task.WhenAny(t, Task.Delay(wait))` without passing `cancellationToken`.
- **Failure scenario:** (1) A second `run_scenes`/`scene_slice` starts after line 176 and runs `SuiteBegin` before the first suite's `SuiteEnd` restores settings/state. (2) `TicksGameSafe()` off main thread has a TOCTOU `NullReferenceException` if `Current.Game` swaps/unloads concurrently right after a suite finishes. (3) If the main thread stalls and the RPC is cancelled, `SceneDispatch` hangs for up to `timeoutMs` (default 600,000 ms = 10 min) instead of unwinding.
- **Minimal fix:** Release `JawaBenchSceneTick.StepOwner = null` in a `finally` inside/after the `SuiteEnd` main-thread callback; read `ticksGame = TicksGameSafe()` inside that same main-thread callback and pass it to `SceneResult`; pass `cancellationToken` to `Task.Delay(wait, ct)` in `SceneDispatch`.

### `CALM_PROFILE_REARM_STALE_WINDOW_AND_CAMPAIGN_SWITCHES` — 2.5 s (or indefinite) stale `Armed=true` and `DebugSettings=false` window after load
- **Location:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalmProfile.cs`, lines 68–89, 268–283.
- **Evidence:**
  - On load (`Current.Game != S.Game`), `Frame()` calls `Rearm()`, which returns early if `LoadedSave(...) == null` (line 76) or `Now - _saveKnownAt < 2.5` (line 78) — **before** calling `S.Rearm(...)` (which runs `R.PutBackAll(...)`).
  - During that 2.5 s delay (or until lease expiry if `LoadedSave` stays `null`), `S.Armed` stays `true`, `action=read` reports Game 1's controls as `HELD` even though Game 2's gates/weather/wild/queue are inactive, and process-wide `DebugSettings.enableStoryteller`, `enableRandomMentalStates`, `enableRandomDiseases` remain `false`.
- **Failure scenario:** (1) A test reloads a save and polls `action=read` or ticks within 2.5 s: `read` reports `HELD` while incidents/quests/mental states/wild spawns run unblocked. (2) Loading a canonical (`CAMPAIGN`) save while a calm profile was armed leaves `DebugSettings` disabled for 2.5 s of active play (or up to 30 min if TPS load tracking is off).
- **Minimal fix:** Put back old-game entries (restoring `DebugSettings` switches and clearing `_needs`) on the *first* frame `!ReferenceEquals(Current.Game, S.Game)` is seen, and surface a `rearming` status rather than Game 1's `HELD` statuses while waiting for `LoadedSave`.

### `SCENE_TICK_SETTLE_SAMPLES_REPLACED_GAME` — `SceneRun.Settle()` runs final `Sample` and `Cast.Reconcile` after `State == "epoch"`
- **Location:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSceneTickCore.cs`, lines 389–407.
- **Evidence:**
  - When the game or map is replaced under a run (`Gone() != null`), `Force("epoch", ...)` transitions `Stage` to `"settling"`.
  - On the next frame, `Settle()` checks `if (tick != _endTick && State != "epoch")` (line 397), yet unconditionally executes lines 401–402 (`Sample(tick, "last", true); if (Cast != null) Cast.Reconcile(...);`).
- **Failure scenario:** If a new save was loaded under the run (typically reusing `mapId == 0`), named probes and `World.Sample` read the **new** game's map/things and emit them as the **old** run's `"last"` trace rows; if returned to main menu, `Sample`/`Cast.Reconcile` throws and emits a spurious `"threw"` fault in the trace.
- **Minimal fix:** Skip lines 398–405 when `State == "epoch"`.

---

## B. Low / No-Impact Findings

### `SCENE_RUN_STAGE_NON_VOLATILE` — Non-volatile `SceneRun.Stage` read across threads
- **Location:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSceneTickCore.cs:139`, `JawaBenchSceneTick.cs:123`, `JawaBenchSceneRunnerTools.cs:256, 310–313, 340`, `JawaBenchVitalsTools.cs:265`.
- **Evidence:** `public string Stage = "new";` is not `volatile` (unlike `JawaBenchSafeAdvance.Run.State`), yet `LockHolder()` (called from GABP/binder threads) reads `r.Stage` twice (`r.Running || r.Stage == "settling"`), and `RunScenes`/`SafeAdvance` poll `Stage != "closed"` and read `State`/`Why`/`HitTick` from thread-pool threads. Low impact on x86-64 TSO with `await Task.Delay` in the loop, though violating the C# memory model.
- **Minimal fix:** Mark `Stage` `volatile` and read `string st = r.Stage;` once in `LockHolder()`.

### `MOD_HOOKS_STALE_AT_ARM_ALWAYS_ZERO` — `Registry.StaleAtArm` can never increment
- **Location:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchModHooksCore.cs`, lines 206–218, 222–233.
- **Evidence:** `Arm()` calls `Leave()` (line 208) before checking `if (m.Sink.GetValue(null) != null) StaleAtArm++;` (line 212). `Leave()` clears all non-null `m.Sink` fields across all `Mods` (line 231), so line 212 always sees `null` and `StaleAtArm` is permanently `0`.
- **Minimal fix:** Count non-null `m.Sink.GetValue(null)` entries in `Mods` before calling `Leave()`.

### `PATCH_SWITCH_ARM_MUTATES_BEFORE_PATCH` — Failed `counter.Patch` leaves `PatchCounted`/`Calls` permanently armed at 0
- **Location:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPatchSwitch.cs`, lines 171–186.
- **Evidence:** `PatchCounted.Add(pk)` (line 175) and `Calls.Arm(pk)` (line 177) run before `counter.Patch(spec.Method, ...)` (line 178), and `Calls.Arm(ok)` (line 182) runs before `counter.Patch(spec.Original, ...)` (line 184). If `counter.Patch` throws, `count` reports `0` (mimicking an inlined caller) instead of `-1` (unarmed), and a retry of `arm_count` skips patching `spec.Method` and reports `success = true`.
- **Minimal fix:** Add to `PatchCounted` only after `counter.Patch` succeeds, and remove newly armed keys from `Calls` in a `catch` block.

### `CALM_PROFILE_CLEAR_DOUBLE_DESTROY_MANHUNTER` — `ClearSite` double-destroys a manhunter wild predator
- **Location:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalmProfile.cs`, lines 244–245, 256.
- **Evidence:** `hostiles` and `predators` are both materialized before line 256 runs `foreach (var x in hostiles.Concat(predators)) x.Destroy(DestroyMode.Vanish);`. A manhunter wild predator (`Faction == null`, `predator`, `HostileTo(player)`) is in both lists, causing a duplicate `Destroy()` call and a red RimWorld `Log.Error`.
- **Minimal fix:** Deduplicate with `new HashSet<Pawn>(hostiles.Concat(predators))` or check `if (!x.Destroyed)`.

### `SAFE_ADVANCE_ONE_EXTRA_TICK_AFTER_SLICE_CANCEL` — `EndedByScene` not checked before `DoSingleTick`
- **Location:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitals.cs`, lines 827–848.
- **Evidence:** `EndedByScene(r)` is only checked on line 846 *after* `tm.DoSingleTick()`. If `r.Scene` was cancelled via `jawa/scene_slice action=cancel` between frames, `SafeAdvance.Frame()` steps one extra tick before noticing, triggering a `ran_past_end` fault in `SceneRun.Settle()`.
- **Minimal fix:** Check `if (EndedByScene(r)) return;` before the `SettledFrames` gate and before entering the ticking loop.

### `VITALS_ENSURE_TICK_HOOK_SPURIOUS_LATCH` — `EnsureEpoch` latches `KCoverage` when Vitals is disarmed
- **Location:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitals.cs`, lines 233–248, 345–352.
- **Evidence:** `EnsureTickHook()` calls `EnsureEpoch(Mono)` even when `Armed == false`, populating `Latch.First` and emitting a `vitals` trigger row (`"game replaced (load or new game): epoch 1"`) when Vitals was never armed.
- **Minimal fix:** Guard `Latch1(t)` in `EnsureEpoch` with `if (Armed)` (and check `Find.TickManager != null`).

### `SCENE_RUN_SETTLE_CLOSE_UNPROTECTED` — `Stage = "closed"` not in `finally` in `SceneRun.Settle()`
- **Location:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSceneTickCore.cs`, lines 408–422.
- **Evidence:** If `_h.Drained()` or `Emit(...)` threw in lines 408–420, `Stage` would remain `"settling"` indefinitely, leaking `LockHolder()` (unlikely since `Cast.Summary()` and `World.Summary()` are pure string builders and `W.Enqueue` catches internally).
- **Minimal fix:** Once `drained || timeout`, execute `Emit` inside `try { ... } finally { Stage = "closed"; }`.

### `CALM_LEASES_FROZEN_ON_MAIN_MENU` — `Root_Play.Update` stops ticking on Main Menu
- **Location:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalm.cs:82, 139–148`, `JawaBenchCalmProfile.cs:268`.
- **Evidence:** Both calm subsystems are driven by a prefix on `Root_Play.Update`, which does not run on `Root_Entry` (Main Menu). Returning to the main menu defers lease expiry and `DebugSettings` restore until a save is loaded again.
- **Minimal fix:** Pump calm lease expiry/restore from `JawaBenchVitalsDriver.Update()` (which is `DontDestroyOnLoad`).

### `MOD_HOOKS_SCOPE_NOT_TRACKED_AND_SILENT_DIGEST_MISS` — `Prove`/`Reset` ignore `scope` mismatch; `digest` ignores unknown `mod`
- **Location:** `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchModHooksCore.cs:42–43, 284–330`, `JawaBenchModHooks.cs:35–48`.
- **Evidence:** `Mod` stores one `Clean`/`Proven` without recording the `scope` passed to `Prove`, so `Reset` with a different `scope` compares mismatched digests. `action=digest` with an unknown `mod` returns `success: true, digests: []` instead of `UNKNOWN_MOD`.
- **Minimal fix:** Store `CleanScope` on `Mod` and require `scope == m.CleanScope` for `verified`; validate `mod` with `r.Find(mod)` in `digest` when non-empty.

### `MINOR_VALIDATION_AND_COUNTER_GAPS`
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSceneTick.cs:294`: `Enum.TryParse(speed, true, out sp)` omits `!Enum.IsDefined(typeof(TimeSpeed), sp)` (unlike `JawaBenchHands.cs:120`), accepting numeric strings like `"99"`.
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalm.cs:338`: `Apply` overwrites `AW.Wild.By` and `UntilS` even when `wildActive` was already held by another tool (e.g. `calm_profile`), breaking `JawaBenchCalmProfile.cs:448`'s `AW.Wild.By == "jawa/calm_profile"` check on `renew`.
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalmProfile.cs:446`: `action=renew` with negative or `NaN` `minutes` silently falls back to `S.P.Minutes` instead of refusing.
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHookGuard.cs:83, 113`: `OrphanExits++` is non-atomic (unlike `Interlocked.Increment(ref OriginalSkipped)` on line 116) if an orphan occurs from a foreign thread during late install.
- `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDeviationCore.cs:234`: `Record.Load(false, false)` clears `SaveDirty = false` on loading a clean save even when `_live.Count > 0` overlay entries remain active (`clean` remains `false` via `Tainted` and `_live.Count`, and `SaveMarkPostfix` still writes `jawaBenchTuned = true`).
