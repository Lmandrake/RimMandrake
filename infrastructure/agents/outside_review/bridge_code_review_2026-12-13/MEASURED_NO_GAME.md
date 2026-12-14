# Bridge review: the 11 open measurements that need no game, measured on Archmagi

Line `RIMMANDRAKE_BRIDGE_REVIEW_SETTLE_THE_11_OPEN_MEASUREMENTS`, 2026-12-13. Source list: `OPEN_MEASUREMENTS.md` (groups "SDK source" and "Archmagi"). Each entry gives the reading, the quoted lines, and one verdict: HOLDS (a real Problem), DOES NOT HOLD, or COULD NOT LOOK with the cause. Nothing here was fixed (two other runs own this code). For a Problem that HOLDS, the smallest fix is written under it.

Sources read:

- RimBridgeServer: `vendor/mod_sources/RimBridgeServer-main` holds no server source (no `Source/` tree; only `Tests/`, `Tools/`, docs). The SDK and server were read by decompiling the assemblies the game loads, `C:\Program Files (x86)\Steam\steamapps\workshop\content\294100\3727949765\1.7\Assemblies\` (`RimBridgeServer.Sdk.dll`, `RimBridgeServer.dll` dated 2026-12-04, `RimBridgeServer.Core.dll`), with ilspycmd 11.2.0.10050. Line numbers below are in the decompiled files. The csproj compiles the companion against this same SDK DLL (`JawaBench.BridgeTools.csproj`, `RimBridgeSdkDir`).
- RimWorld 1.7: the RimSage 1.7 index (`mcp__rimsage17__*`), decompiled source; line numbers are that index's.
- KCSG: the shipped Vanilla Expanded Framework, workshop `2023507013` (its `Source/` and its `1.7/Assemblies/KCSG.dll`, decompiled), and the vendored copy `vendor/mod_sources/VanillaExpandedFramework-main`.
- Recorded runs: the SteveDesktop test queue `/mnt/d/RimTest/testq*/attempts/` and the bundle folder `/mnt/d/ClaudeWork/rimmandrake/bundles/WB-pipeline-bridge-20261125-192133/` on SteveDesktop.
- Companion code: this repo at the line's start (`src/RimMandrake/bridgetools/JawaBench.BridgeTools/`).

## Verdicts

| finding | unit | verdict |
|---|---|---|
| `family-invokeasync-omits-cancellation-token` | 16 units | HOLDS |
| `kcsg-sizes-guard-fails-open` | cs03 | DOES NOT HOLD |
| `lineage-fate-misreads-nested-destroy` | cs10 | HOLDS |
| `thing-screen-rects-drops-multicell-things` | cs14 | HOLDS |
| `profile-instant-flip-reads-fail` | py01 | DOES NOT HOLD (not reached in any recorded run) |
| `biome-quicktest-reads-retired-player-log` | py02 | DOES NOT HOLD as a false clean; the script stops with FileNotFoundError instead |
| `read-only-raid-preview-advances-verse-rand` | cs06 | HOLDS |
| `reimplant-success-true-if-already-same` | cs07 | DOES NOT HOLD |
| `pawn-portrait-stale-file-passes-read-back` | cs14 | DOES NOT HOLD |
| `pawn-portrait-forcedirty-swallowed` | cs14 | DOES NOT HOLD |
| `anomaly-knowledge-nowhere-to-go-message-incomplete` | cs17 | HOLDS (two named cases) |

## family-invokeasync-omits-cancellation-token: HOLDS

Question: does a queued body that got no token still run after the client cancels? Yes. Without a token nothing can take the queued body off the main-thread queue, and the next frame's `Pump` runs it.

`RimBridgeServer.Sdk/IRimBridgeMainThread.cs:11` (the token is optional):

```
Task<T> InvokeAsync<T>(Func<T> func, CancellationToken cancellationToken = default(CancellationToken));
```

`RimBridgeServer/RimBridgeMainThread.cs:149-176` (the server's implementation, reached through `RimBridgeMainThreadClient.InvokeAsync`). The body is queued first. Only a token that can be cancelled registers `CancelIfPending`:

```
MainThreadWorkItem<T> workItem = new MainThreadWorkItem<T>(func);
lock (Sync) { Pending.Enqueue(workItem); }
CancellationTokenRegistration registration = default;
if (cancellationToken.CanBeCanceled)
{
    registration = cancellationToken.Register(() => { workItem.CancelIfPending(); });
}
```

`RimBridgeMainThread.cs:36-41, 60-68`: `ExecuteIfPending` runs the body unless state already left 0; only `CancelIfPending` moves it to 3 (cancelled) while pending. `RimBridgeMainThread.cs:77-98`, `Pump()`, called each frame from `Root_Update_Patch.cs:16`, dequeues and runs every pending item.

Who cancels the token: `RimBridgeServer.Core/OperationRunner.cs:71-91`. A server-side deadline (`_rimBridgeTimeoutMs`, default 60 000 ms, clamped 1 000 to 14 400 000; `AnnotatedExtensionCapabilityProvider.cs:213-227`) cancels a linked token. The runner then returns a `TimedOut` envelope at once, while the work task goes on:

```
deadline.Cancel();
...
TimeoutException exception2 = new TimeoutException($"The operation did not finish within {options.TimeoutMs} ms.");
return OperationEnvelope.TimedOut(operationId, options.CapabilityId, startedAtUtc, CreateError(exception2, options.TimeoutCode));
```

The tool method gets that linked token only as its own `CancellationToken` parameter (`AnnotatedExtensionCapabilityProvider.cs:164, 317`). A tool that calls `ctx.MainThread.InvokeAsync(() => ...)` without passing it leaves the queued body without a cancel route. So, with frames stopped (a long event, a load): the call times out, the client is told `timed_out`, a retry queues a second body, and both bodies run when frames resume.

Not read: whether a client disconnect (as opposed to the server deadline) cancels the token passed into `RunAsync`. That is in the transport (`Lib.GAB.dll`), not decompiled here. It does not change the verdict: whichever source cancels the token, a call that did not pass it cannot be dequeued.

Smallest fix: pass the bound token at each site, `ctx.MainThread.InvokeAsync(() => ..., cancellationToken)`, adding a `CancellationToken cancellationToken` parameter to the tool methods that lack one (the binder fills it, `AnnotatedExtensionCapabilityProvider.cs:317`). Note what it buys: `CancelIfPending` drops only a body that has not started. A body that is already running finishes. A body that has not started is the whole stalled-frames case.

## kcsg-sizes-guard-fails-open: DOES NOT HOLD

Question: is there a public `Sizes`, and when is it set? There is a public instance property `Sizes`, set for every `StructureLayoutDef` at startup, before any bridge call can run.

Shipped source, workshop `2023507013/Source/KCSG/Defs/StructureLayoutDef.cs` (the vendored copy has the same lines):

```
39:        internal IntVec2 sizes;
55:        public IntVec2 Sizes { get => sizes; }
60:        public void ResolveLayouts()
...
66:            sizes = new IntVec2(width, height);
```

`Source/KCSG/StartupActions.cs:7, 15, 33-35`: `[StaticConstructorOnStartup] internal class StartupActions` runs `layouts[i].ResolveLayouts();` over `DefDatabase<StructureLayoutDef>.AllDefsListForReading`. The shipped 1.7 `KCSG.dll` decompiles to the same: `public IntVec2 Sizes` (line 68), `sizes = new IntVec2(num, count);` (84), and `StartupActions` carries `[StaticConstructorOnStartup]` and calls `ResolveLayouts()` (33).

The companion asks for `defType.GetProperty("Sizes", BindingFlags.Public | BindingFlags.Instance)` (`JawaBenchKcsgTools.cs:79, 168`), which finds that property. The size is non-zero whenever the layout's first grid has a row. The only path to a zero size is a layout whose `ResolveLayouts` threw at startup (for example an empty `layouts` list, `layouts[0]`); KCSG cannot generate such a layout either.

## lineage-fate-misreads-nested-destroy: HOLDS

Question: does Destroy run before the ingest or absorb event is recorded? Yes, in both. `Destroy()` is called inside the body of `Thing.Ingested` and of `Thing.TryAbsorbStack`. The companion records `ingest` and `absorb` in Harmony postfixes, so the nested destroy's own postfix records first.

`Verse/Thing.cs:2005-2182`, `Ingested` (end of the body):

```
if (flag8 && !Destroyed)
{
    Destroy();
}
PostIngested(ingester);
return nutritionIngested;
```

`Verse/Thing.cs:1574-1602`, `TryAbsorbStack`:

```
if (other.stackCount <= 0)
{
    other.Destroy();
    return true;
}
```

Companion: `JawaBenchSituationalTools.cs:182-189` patch `TryAbsorbStack` and `Ingested` with prefix, postfix and finalizer. `AbsorbPostfix` and `IngestPostfix` (484-495, 529-539) call `AddLineage`, which gives the event its `seq` at the moment it is added (454-458). `DestroyPostfix` (557-561) adds the destroy event with `__state.E.seq = Lineage.Add(__state.E)` when the nested `Destroy` returns, which is before the outer postfix. `JawaBenchHookGuard.Admit` (`JawaBenchHookGuard.cs:92-96`) is depth-free per guard, so the nested destroy is admitted. Then the fate rule (1268-1272) needs `destroy.seq > ingest.seq`, which is false. A meal eaten whole reads `destroyed:Vanish`, not `eatenBy:<pawn>`, and a stack absorbed whole reads `destroyed:<mode>`, not `absorbedInto:<stack>`.

A second effect of the same order (from the code, not run): in `IngestPostfix`, `eaten = __state.I0 - __instance.stackCount`. A whole meal is not split (`numTaken == stackCount` sets `flag8` and skips `SplitOff`), so the count stays the same and the whole-meal event records `count` 0.

Smallest fix: in the fate rule, link an `ingest` or `absorb` event to a destroy of the same thing whatever their order, for example `Math.Abs(destroy.seq - ingest.seq) == 1` or a `consumedWhole` flag that the postfix sets when `__instance.Destroyed` (ingest) or `other.Destroyed` (absorb) is true. Fix the fake to record the engine's order (the review cites `rimdrive/fake.py` line 127 as recording ingest first; not re-read here). Record `eaten` for a whole meal as `__state.I0`.

## thing-screen-rects-drops-multicell-things: HOLDS

Question: is the first cell met for an odd footprint ever not its Position? Yes, for every odd footprint wider or deeper than one cell whose south-west corner lies inside the rect.

`Verse/CellRect.cs:176-187`, `Cells` walks z then x from the minimum corner:

```
for (int z = minZ; z <= maxZ; z++)
{
    for (int x = minX; x <= maxX; x++)
    {
        yield return new IntVec3(x, 0, z);
```

`Verse/GenAdj.cs:595-599`, `OccupiedRect`:

```
AdjustForRotation(ref center, ref size, rot);
return new CellRect(center.x - (size.x - 1) / 2, center.z - (size.z - 1) / 2, size.x, size.z);
```

`AdjustForRotation` (GenAdj.cs:626-743) moves the centre only for an even dimension. For a 3x3 thing at Position (cx, cz), the footprint starts at (cx-1, cz-1), and `Cells` meets that corner first. The companion line (`JawaBenchArtboardTools.cs:824` at this line's start; 733-738 in the review):

```
if (!seen.Add(t.thingIDNumber) || t.Position != c) continue;
```

At the corner, `seen.Add` marks the thing and `Position != c` skips it. At the centre, `seen.Add` is false and skips it again, so the thing gets no row. Even footprints at some rotations (for example 2x2 rotated South, which moves the centre by (-1,-1) before the min) are dropped the same way.

Smallest fix: test Position before marking, `if (t.Position != c || !seen.Add(t.thingIDNumber)) continue;`.

## profile-instant-flip-reads-fail: DOES NOT HOLD (not reached in any recorded run)

Question: count the 0.0 s flips in the recorded runs. 0 of 4 recorded readings.

The bundle folder's `b_PROFILE.log` (SteveDesktop, `/mnt/d/ClaudeWork/rimmandrake/bundles/WB-pipeline-bridge-20261125-192133/b_PROFILE.log`) holds one line and no flip:

```
PROFILE UNMEASURED: SessionError: No bridge token (CLI/env/Player.log). Is RimWorld running with RimBridgeServer active?
```

The test-queue runs of that bundle are the recorded PROFILE readings. A search for `test again in|test file back reads` in all attempts under `/mnt/d/RimTest/testq*/attempts/` (2 540 attempts) found 4 readings:

```
testq.b/attempts/J20261125T205643Z-b87e32.a1/proof_A2.log  PROFILE PASS: ... test again in 1.59 s; a listed save reads campaign
testq/attempts/J20261125T203007Z-82a495.a1/proof_A1.log    PROFILE PASS: ... test again in 1.93 s
testq/attempts/J20261125T203007Z-82a495.a1/proof_A2.log    PROFILE PASS: ... test again in 1.93 s
testq/attempts/J20261125T204039Z-582634.a1/proof_A2.log    PROFILE FAIL: test file back reads test after 2.45 s, want test within 2 s
```

Lowest flip 1.59 s, none at 0.0 s. A reason that fits the readings (from the code, not proved): the clause calls `jawa/static_call`, which reads the profile, just before it restores the file (`bridge_bundle_proof.py:850-861`). With a 2 s re-read window, the first poll after the restore lands inside that window, so the flip cannot be immediate. The 2.45 s FAIL is the end-of-call reading that `_wait_profile`'s docstring (1012-1013) says was fixed by timing from the start of the call.

The `or 99` defect is real in the code (the review reproduced it on the verdict function), but the clause did not reach it in any recorded run. It is polish, not a reached Problem. One-line fix when someone next touches `bridge_bundle_proof.py:160`: `d.get("flipS") is None or d["flipS"] > 2.0`.

## biome-quicktest-reads-retired-player-log: DOES NOT HOLD as a false clean

Question: stat the base Player.log on ArchBig against `Logs\Player.log`. The base file does not exist, so the script cannot read a stale file and report it clean. It stops instead.

```
ArchBig  .../LocalLow/Ludeon Studios/RimWorld by Ludeon Studios/Player.log       No such file or directory
ArchBig  .../Logs/Player.log  (a link to Logs.a)                                 246545 bytes, 2026-12-13 21:03:46 PST
Steve    /mnt/c/Users/sjlewis/.../RimWorld by Ludeon Studios/Player.log          No such file or directory
Steve    /mnt/c/Users/sjlewis/.../Logs/Player.log                                215328 bytes, 2026-12-13 20:13:11 PST
```

`prove_biome_quicktest.py:7` hard-wires `%USERPROFILE%\...\Player.log`. Its first act per biome is `since = log_size()` (line 59), `os.path.getsize(LOG)` (18-19), which raises FileNotFoundError on both boxes. So the reviewed harm (each biome printed with `errors 0`) does not happen today. The cause, a 1.6 path on a 1.7 fleet, is real: the script cannot run at all. If anyone puts a file at the old path again (for example a copy back for a 1.6 test), the false clean returns.

Smallest fix (for the dead script): take the log path from `game_paths` (`_log_folder`, which already picks `Logs\` or `Logs.a\` on 1.7) instead of line 7.

## read-only-raid-preview-advances-verse-rand: HOLDS

Question: does `GenCollection.RandomElementWithFallback` draw from Verse.Rand? Yes, whenever the list is not empty.

`Verse/GenCollection.cs:300-307` → `TryRandomElement` (370-395) → `RandomElement` (276-298):

```
public static T RandomElementWithFallback<T>(this IEnumerable<T> source, T fallback = default(T))
{
    if (source.TryRandomElement(out var result))
...
result = collection.RandomElement();
...
return list[Rand.Range(0, list.Count)];
```

`JawaBenchEventTools.cs:262-269` (`jawa/raid_preview`, described "Read-only" at 241) calls it with no `Rand.PushState` when `parms.faction` is null and at least one hostile faction can stage attacks. So each such preview advances the game's random stream. Not read: whether `StorytellerUtility.DefaultParmsNow` (line 256) also draws.

Smallest fix: wrap the body of `jawa/raid_preview` in `Rand.PushState(); try { ... } finally { Rand.PopState(); }`, as `manhunter_preview` does. The same call at 583-586 is in `jawa/fire_raid`, which changes the game anyway.

## reimplant-success-true-if-already-same: DOES NOT HOLD

Question: does `ReimplantXenogerm` have a silent return other than the Biotech check the tool already refuses on? No.

`RimWorld/GeneUtility.cs:165-188`:

```
public static void ReimplantXenogerm(Pawn caster, Pawn recipient)
{
    if (!ModLister.CheckBiotech("xenogerm reimplantation"))
    {
        return;
    }
    QuestUtility.SendQuestTargetSignals(...);
    recipient.genes.SetXenotype(caster.genes.Xenotype);
    ...
```

The only early return is `CheckBiotech` (`Verse/ModLister.cs:366-369`, true when Biotech is installed). The tool refuses before the call when `!ModsConfig.BiotechActive` (`JawaBenchSocietyTools.cs`, `GeneReimplant`, "Biotech is not active..."), and an active DLC is an installed one. Every other path either completes `SetXenotype` or throws, and the tool catches a throw as `Fail` (1257-1258). So `copied = r.genes.Xenotype == casterXenoBeforeDef` cannot read true for a call that did nothing.

## pawn-portrait-stale-file-passes-read-back: DOES NOT HOLD

Question: does `TextureAtlasHelper.WriteDebugPNG` have a path that returns without writing? No.

`Verse/TextureAtlasHelper.cs:36-43`:

```
public static void WriteDebugPNG(RenderTexture atlas, string path)
{
    Texture2D texture2D = new Texture2D(atlas.width, atlas.height, TextureFormat.ARGB32, mipChain: false);
    RenderTexture.active = atlas;
    texture2D.ReadPixels(new Rect(0f, 0f, atlas.width, atlas.height), 0, 0);
    RenderTexture.active = null;
    File.WriteAllBytes(path, texture2D.EncodeToPNG());
}
```

It has no branch: `File.WriteAllBytes` either writes or throws, and `jawa/pawn_portrait` turns a throw into `Fail("WriteDebugPNG threw: ...")` (`JawaBenchRenderTools.cs`, `PawnPortrait`). So an old PNG at `path` cannot pass the read-back after a failed write. The remaining part, `catch { }` around `new FileInfo(path).Length` reporting 0 bytes, is polish: the file was just written by the same thread.

## pawn-portrait-forcedirty-swallowed: DOES NOT HOLD

Question: does `PortraitsCache.SetDirty` have a throw path? No.

`RimWorld/PortraitsCache.cs:154-164`, over a static dictionary built at field initialisation (113):

```
public static void SetDirty(Pawn pawn)
{
    foreach (var (_, dictionary2) in cachedPortraits)
    {
        if (dictionary2.TryGetValue(pawn, out var value) && !value.Dirty)
        {
            dictionary2.Remove(pawn);
            dictionary2.Add(pawn, new CachedPortrait(value.RenderTexture, dirty: true, value.LastUseTime));
```

It changes only the inner dictionary while it walks the outer one, and the tool has already proved `p` non-null. `PortraitsCache.Get` (121-152) renders again for a dirty entry (`else if (value.Dirty) portraitParams.RenderPortrait(...)`) and renders fresh for a missing one. So the empty `catch { }` hides nothing and the promise of a fresh render holds.

## anomaly-knowledge-nowhere-to-go-message-incomplete: HOLDS (two named cases)

Question: read `ResearchManager.ApplyKnowledge` for two paths, overflow with no project, and a project already finished.

`RimWorld/ResearchManager.cs:345-369`:

```
ResearchProjectDef project = GetProject(category);
if (project != null)
{
    if (ApplyKnowledge(project, amount, out var remainder) && remainder > 0f)
    {
        amount = remainder;
        flag = true;
    }
}
else
{
    flag = true;
}
if (flag && category.overflowCategory != null)
{
    ApplyKnowledge(category.overflowCategory, amount);
}
```

`ResearchManager.cs:371-390`, with `IsFinished => ProgressReal >= Cost` and `Cost` = `knowledgeCost` for a knowledge project (`Verse/ResearchProjectDef.cs:120-131`):

```
if (project.PrerequisitesCompleted && project.IsFinished)
{
    remainder = anomalyKnowledge[project] - project.knowledgeCost;
    anomalyKnowledge[project] = Mathf.Min(anomalyKnowledge[project], project.Cost);
    FinishProject(project, doCompletionDialog: true, null, doCompletionLetter: false);
    return true;
}
```

- Overflow with no project: with no project in the category, the whole amount goes to the overflow category. If that category has a project, the knowledge lands there and the tool's `overflowKnowledgeBefore/After` show it, which is correct. If the overflow category has no project either (and no overflow of its own), the knowledge goes nowhere. The tool's message (`JawaBenchZoneTools.cs:659-663`) tests only `projectBefore == null && kd.overflowCategory == null`, so it reads "applied" with `success = true`.
- Project already finished: the amount is added, the remainder is the whole amount, and the stored knowledge is capped back to `Cost`, so the project gains nothing. With no overflow category the amount is lost, and the message reads "applied". `FinishProject` is also called again, with `doCompletionDialog: true`; the tool does not report this side effect.

Smallest fix: count what landed, `delivered = (knowledgeAfter - knowledgeBefore) + (overflowKnowledgeAfter - overflowKnowledgeBefore)`, and when `delivered <= 0` say "the knowledge had nowhere to go" with `success = false` (or a `delivered` field that the caller reads).

## The 22 live-game measurements: which tools have a Python caller

Tiers are from `fable/tables/tool_tiers.csv` (tier 1: called in the recorded 74 min; 2: callers in 3+ files; 3: callers in 1-2 files; 4: proof or selftest only; 5: no Python caller). The tool is the one whose `[Tool(...)]` encloses the finding's code at this line's start. For a shared helper, every tool that reaches it is listed.

Measure when a game is free (a Python caller in live use, tiers 1-3):

| finding | tool (tier) |
|---|---|
| `destroy-batch-pawn-guard-covers-spawned-pawns-only` | jawa/destroy_batch (1) |
| `terrain-capture-top-reads-overlay` | jawa/get_terrain_batch (1) |
| `get-defs-list-cap-cuts-silently` | jawa/get_defs (1); `problems_by_tool_tier.json` files it under jawa/get_roof_batch, a mismatch: the code is `Scalars`/`DeepSerializeValue` of jawa/get_defs |
| `spawn-batch-stuffless-op-logs-red-error` | jawa/spawn_batch (1), read with jawa/drain_log (1) |
| `objects-remove-no-map-guard` | jawa/world_objects_remove (1) |
| `send-letter-no-read-back` | jawa/send_letter (2) |
| `select-things-success-not-read-back` | jawa/select_things (2) |
| `drive-deepen-levels-has-no-default` | jawa/flowworks_excavation_drive (2) |
| `flowworks-pulse-abandons-a-pulse-in-flight` | jawa/flowworks_pulse (2) |
| `mapcomp-cleanup-via-main-thread` | jawa/map_comp_timing (2) |
| `tps-explained-open-scope-double-counts` | `JawaBenchTpsExplained.Take`, read by the sampler behind jawa/tps_report (2) |
| `deviation-undo-deletes-prior-journal` | `priorJournal` is reported by jawa/companion_handshake (2) and jawa/patch_switch (4) |
| `tick-wait-timeout-blind-during-stall` | helper `WaitForGameTicks`, reached by jawa/order_pawn (1), jawa/ordered_job (1), jawa/do_bill_now (2), jawa/map_comp_timing (2), jawa/pawn_flight (2), jawa/prioritized_work (2), jawa/pawn_use_ability (3), jawa/pawn_use_verb (3), jawa/thing_tick_timing (4) |
| `scene-slice-wait-is-the-run-budget` | jawa/run_scenes (3) |
| `deepfire-binds-first-type-copy` | helper `HarmonyLibTypeByName`, in deepfire/debug_workgiver (3) and deepfire/force_apply_job (3) |
| `mod-hooks-prepatcher-twin-takes-plain-name` | `JawaBenchModHooks.Registry`, read by jawa/mod_hooks (3) and by the scene tick of jawa/run_scenes (3) |

A Python caller only in a proof or selftest (tier 4); measure after the tiers above:

| finding | tool (tier) |
|---|---|
| `tick-timing-cleanup-through-main-thread` | jawa/thing_tick_timing (4) |
| `alloc-landings-cap-reads-none` | jawa/alloc_probe (4) |

No Python caller (tier 5); no live measurement owed until a caller exists:

| finding | tool (tier) |
|---|---|
| `droid-format-tier-set-unchecked` | jawa/droid_format_tier (5) |
| `gene-set-apply-not-read-back` | jawa/gene_random_set (5) |

Python scripts, not bridge tools (no tier; measured by running the script itself with a save loaded):

| finding | script |
|---|---|
| `no-throwaway-guard-before-destroying` | `prove_debug_action_menu.py` and the two other scripts the finding names |
| `cache-audit-repaints-a-loaded-save` | `prove_world_cache_audit.py` |
