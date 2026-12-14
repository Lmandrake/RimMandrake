# Code review: Bridge unit cs08: 15 files from /Users/mandrake/ClaudeWork/scratch/bridge-scan/units/cs08.txt (JawaBench companion tools: GSS playtest runner, research/time, VF aerial, factions, scene tick, map info, world core, scenario parts, heap census, mod settings batch, hook-guard units, job trace, stall probe, storyteller comps, tick wait)

- Level and mode: standard, repo
- Reviewer and date: Claude Opus 5.5 (bridge-scan unit cs08), 2026-12-12
- Who waits: an agent driving a live RimWorld over GABP: every [Tool] lambda runs inside one main-thread frame, so its run time is a frame the whole game waits on
- Who waits: gss_playtest_runner.py: polls jawa/gss_playtest_status every 2 s against a 1500 s run budget, then reads the verdict from the journal
- Who waits: src/RimMandrake/Utils/artboard/live.py: one jawa/gss_stage call per look board, 600 s socket timeout
- Who waits: src/RimMandrake/Utils/heap_bisect.py: one jawa/heap_census action=census per reload, a measuring session nobody plays
- Who waits: callers of WaitForGameTicks (order/ability/flight/zone/job tools): a tool call that waits up to its own timeoutSeconds off the main thread
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a wrong or false result that a caller (an agent, the Python playtest verdict, the world pipeline) acts on in ordinary operation, traced in the cited source or seen in a recorded journal, or provably dead code; a main-thread or memory cost becomes a Problem only with a measured size, and a rare abort or stall path is polish (RimMandrake classes every rare failure as polish). A recorded run that hits a polish path would promote it.
- Polish/pedantic line: Polish has a plausible effect on a live game, a playtest verdict, or the next agent editing these tools (a missing restore, stale Description text, a retained game object); a naming or layout choice with no effect on any call, verdict or reader is pedantic.

**Verdict: 3 Problems to act on, 0 declined Problems for a decision, 0 open questions, 14 polish lines (none acted on alone), 1 pedantic.**

## Coverage

- Read: all 15 unit files, whole: JawaBenchGssPlaytest.cs (1293 lines), JawaBenchResearchTimeTools.cs, JawaBenchVehicleAerialTools.cs, JawaBenchFactionTools.cs, JawaBenchSceneTick.cs, JawaBenchMapInfoTools.cs, JawaBenchWorldCore.cs, JawaBenchScenarioTools.cs, JawaBenchHeapCensus.cs, JawaBenchModSettingsFieldsBatchTools.cs, TpsMathSelfTest/UnitsHookGuard.cs, JawaBenchJobTrace.cs, JawaBenchStallProbe.cs, JawaBenchStorytellerCompsTools.cs, JawaBenchWait.cs; promise sources: skills/rimbridge-companion/SKILL.md, skills/rimbridge-companion/references/traps.md, skills/rimbridge/SKILL.md sections 1-2; callers and callees read to trace claims: GimmeSomeSlack/northstar/gss_playtest_runner.py, FlowWorks/northstar/playtest_runner.py (verdict, combine), JawaBenchFlowWorksPlaytest.cs (PWait, PlaytestVerdict, pRuns), JawaBenchWaitCore.End, GimmeSomeSlackMod.cs / AerialSettings.cs / RM_HoseSettings.cs (settings fields and Apply), CordBuilder.cs worker, Utils/artboard/live.py, Utils/heap_bisect.py, infrastructure/state/facts/heap_reload_ratchet_2026-11-06.md, bridgetools/HOOKS.md row for JobTrace, closed item VEHICLE_FRAMEWORK_AERIAL_DEBUG_1.md, ledger events on FACTION_NAMES_ARE_GENERATED_1
- Ran: python3 -I read-only parses of the 24 committed GSS playtest journals under design/concepts/GimmeSomeSlack/version/previous/0.1.0/in_game/ (run_start settings, ui checks, scene statuses, skipped lists); git log / git grep over the RimMandrake checkout (read only); grep counts of InvokeAsync sites with and without cancellationToken in the unit; no build, no selftest, no game (done = report, read only)
- COULD NOT LOOK: whether the RimBridgeServer SDK cancels a queued ctx.MainThread.InvokeAsync when the caller's call is cancelled; the SDK source is not in the repo or ~/checkout; needed: read the SDK's MainThread dispatcher or time a cancelled call live; main-thread time of jawa/gss_stage kind=gss_ticks (up to 2000 DoSingleTick in one call) and of the GSS site search (GFindRectOn / GPrepareSiteOn) on a large map; no game may run in this review; needed: TPS-record frame time around one call on the full list; MB kept alive by a Map held in gRuns or JawaBenchSceneTick.RunMap after a load; needed: jawa/heap_census action=floor oldMapsAlive and usedMB after a GSS full walk with its save_reload_b resume

## Problems

### faction-rename-drops-unmatched-defname

- Reason and action: promise-not-kept, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFactionTools.cs`:240-254 (`FactionNameSet`)
- Promise: "ResultDescription of jawa/faction_name_set: "Per op: defName, before, after, changed, and refused with a reason when skipped. Plus changedCount and refusedCount. A refusal is always reported, never swallowed.""
- Concrete case: action=set names="Pirate=Blackstar Company" dryRun=false on a Biotech world, where PirateWaster replaces Pirate so no Pirate faction was generated (the case faction_create's own Description names): results [], changedCount 0, refusedCount 0, success true, message "0 faction(s) renamed, 0 refused." A defName typo in defNames gives the same clean-looking reply. The world-remake plan names this tool for its rename step (design/RimMandrake/world_remake_2026-10-19/15_conductor_plan.md S8b/c); how that step reads the reply was not checked.
- Evidence: source-trace, read FactionNameSet lines 240-254 (the only-filter skips with continue and writes no row) and 283-347 (rows and counts come only from factions that matched); no other code adds a row for a requested defName
- Why this class and action: RimMandrake maps this onto promise-not-kept with the ResultDescription as the page entry; the input is ordinary because callers type defNames and factions go missing by replacesFaction
- Smallest fix: track which entries of `only` matched a faction; after the loop add a refused row ("no faction of this def in this world") and refusedCount++ for each unmatched one
- Cost of the change: touches function; revert-commit; regression risk: no selftest or prove script exercises jawa/faction_name_set (git grep found none); the fix needs its own red-first test, live or against a stub FactionManager

```
if (!clearing)
    foreach (var k in wanted.Keys) only.Add(k);
...
foreach (var f in fm.AllFactionsListForReading)
{
    cancellationToken.ThrowIfCancellationRequested();
    if (f?.def == null) continue;
    if (only.Count > 0 && !only.Contains(f.def.defName)) continue;
```

### settings-flip-check-cannot-fail-for-unchanged-fields

- Reason and action: promise-untested, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGssPlaytest.cs`:1046-1064 (`GScnUi`)
- Promise: "jawa/gss_playtest_start Description and file header: the ui scene covers "every settings toggle"; the check is named "every settings field flipped and restored without a red error""
- Concrete case: With the shipped default cordsPerConnection = 1 (recorded in all 10 journals), the loop sets 1 -> 1, so a build whose cord layer throws whenever CordsMax is 2 or 3 still passes the check and the ui scene reads PASS. RM_HoseSettings.defaultLook (string) and GimmeSomeSlackSettings.excludedConduits (List<string>) are skipped with no record while the check still says every field.
- Evidence: source-trace, read GScnUi lines 1040-1064: ints become Math.Max(1, was/2), so a field at 1 stays 1; strings and lists fall to `else continue` unrecorded; the check never compares now with was. Read the committed journals: every recorded run_start (10 runs) holds GimmeSomeSlackSettings.cordsPerConnection = 1, and RM_HoseSettings.maxLengthDefaults = 1; GimmeSomeSlackMod.cs:255 makes cordsPerConnection a player slider 1-3
- Smallest fix: when now equals was pick another legal value (int: was + 1; float: was + 0.25), and add every skipped or unchanged field to a list that fails the check or is printed as NOT READ beside it
- Cost of the change: touches lines; revert-commit; regression risk: covered only by a live GSS walk; a red-first case is a run on a map with cordsPerConnection = 1 and a planted throw at CordsMax 2

```
object was = f.GetValue(null), now;
if (f.FieldType == typeof(bool)) now = !(bool)was;
else if (f.FieldType == typeof(float)) now = (float)was * 0.5f + 0.25f;
else if (f.FieldType == typeof(int)) now = Math.Max(1, (int)was / 2);
else if (f.FieldType.IsEnum) { ... }
else continue;
...
Check("every settings field flipped and restored without a red error", flips.Count == 0, flips);
```

### flowworks-run-guard-checked-twice

- Reason and action: dead, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGssPlaytest.cs`:101 (`GssPlaytestStart`)
- Concrete case: Search scope: the whole method (lines 86-115) and every writer of pRun in bridgetools/JawaBench.BridgeTools/*.cs (git grep pRun). Line 101 cannot be reached with its condition true, so its second refusal message never prints.
- Evidence: source-trace, read GssPlaytestStart lines 94-101: the same condition returns at line 94-95; between it and line 101 only gRun.Abort runs, whose body (GssCleanup, WriteEnd, Write) never writes pRun; pRun is written only by the FlowWorks playtest tools (JawaBenchFlowWorksPlaytest.cs:121 and its start path), which nothing here calls
- Smallest fix: delete line 101
- Cost of the change: touches lines; revert-commit; regression risk: none: the earlier guard keeps the behaviour

```
if (pRun != null && pRun.state == "running")
    return Fail("A FlowWorks playtest run is active: " + pRun.id + ". Collect or abort it before starting a GSS playtest.");
...
if (pRun != null && pRun.state == "running") return Fail("A FlowWorks playtest run is active: " + pRun.id + "; one runner at a time.");
```


## Polish (reported once, not acted on alone)

- **aborted-scene-iterator-never-disposed** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGssPlaytest.cs`:441-447 (`GRun.Abort`): not handled: an abort mid-scene (map change, force restart, 1500 s) drops the iterator undisposed, so soak's weather restore never runs and a ui settings or tab field stays flipped in the live game.
- **ui-scene-passes-with-skipped-checks** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGssPlaytest.cs`:1089-1093 (`GScnUi`): When no colonist reaches the reel, two float-menu checks are skipped yet the scene status is PASS, so the run verdict reads PASS with only the reason text saying NOT READ (never hit in 11 recorded ui scenes).
- **hose-settings-flipped-with-no-apply** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGssPlaytest.cs`:1045 (`GScnUi`): RM_HoseSettings has no static Apply, so its flipped fields are never applied; the check exercises hose settings only through whatever reads them in the next two frames.
- **gss-runs-keep-old-maps-alive** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGssPlaytest.cs`:246, 321 (`gRuns / GRun.map`): Every GSS run stays in the static gRuns with its Map, so each run whose game was later unloaded keeps that old Map alive for the process; MB not measured. FlowWorks' pRuns has the same shape.
- **scene-run-holds-last-game** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSceneTick.cs`:31-32, 150-157 (`JawaBenchSceneTick.Take`): JawaBenchSceneTick.RunGame and RunMap keep the last run's Game and Map strongly referenced after it closes, so one old game survives each load until the next run; bounded at one, size not measured.
- **invokeasync-without-cancellation-token** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchResearchTimeTools.cs`: traps.md section 3 says always pass cancellationToken to InvokeAsync; 26 of 31 sites in this unit do not, so a call the caller already timed out may still mutate the game later. SDK behaviour unseen.
- **tick-wait-timeout-blind-during-stall** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWait.cs`:37-50 (`WaitForGameTicks`): not handled: while the main thread is stalled each poll's InvokeAsync does not return, so timeoutSeconds is not enforced; the wait ends only when frames resume or the bridge cancels the token.
- **gss-ticks-op-stalls-one-frame** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGssPlaytest.cs`:192-197 (`GssStageOp`): kind=gss_ticks runs up to 2000 ticks inside one main-thread call, freezing the game for that whole span; recipes ask 30 and 120 and no time was measured.
- **gss-stage-end-typo-becomes-open** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGssPlaytest.cs`:220 (`GssStageOp`): A gss_hose op with an unknown end= value is laid as Open and reported ok instead of refused (design rule 1); recipes.py generates the values, so no caller is known to send a bad one.
- **gss-run-id-collides-within-a-second** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGssPlaytest.cs`:338-341 (`GRun`): not handled: two starts with one seed in the same UTC second (a force restart) share a run id, so the second appends to the first's journal and replaces its gRuns entry.
- **only-generated-description-says-label** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFactionTools.cs`:192-195, 268-269 (`FactionNameSet`): onlyGenerated's Description and refusal text say "already wearing its def label", but since 2026-08-21 the test compares against the authored name (fixedName first), so the text misleads a caller about why a faction was refused.
- **null-name-fixedname-faction-reads-not-generated** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFactionTools.cs`:112-113 (`FactionNameGet`): not handled: a fixedName faction whose stored name is null (left by the pre-2026-09-03 clear) wears its label, yet reads isGenerated false and clear refuses to repair it.
- **ground-aerial-never-run-live** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVehicleAerialTools.cs` (`VehicleGroundAerial`): jawa/vehicle_ground_aerial has never run against a real aerial vehicle (its closed item says so) and nothing calls it, so its orphan checks are read from source only.
- **guard-unit-asserts-language-semantics** at `src/RimMandrake/bridgetools/TpsMathSelfTest/UnitsHookGuard.cs`:135-150 (`T_RecorderGameExceptionCountedNotSwallowed`): Its first assert (the exception reaches the caller) tests C# try/finally, not the recorder, so no broken guard can fail it; only the NoteThrew count is a real check.

## Pedantic (1, never acted on)

- local-function-and-wrapper-names

## Rejected claims

- **research-reapply-called-twice-is-waste** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchResearchTimeTools.cs`:17-24, 142-145: deliberate and on record: the file header states the belt-and-suspenders choice, the results carry reapplyUnlocksCalled, and the call is a manual test-setup tool with no recurring caller
- **heap-census-freezes-main-thread** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHeapCensus.cs`:264-272: the Description states it ("Freezes the main thread for the collection, seconds on a large list; a measuring tool, never for play") and its one caller, heap_bisect.py, is a measuring session

## Summary

- Counts: 3 Problems (all `fix`, all verified, 0 declined, 0 open), 14 polish, 1 pedantic, 2 rejected self-raised claims.
- Top Problem: `faction-rename-drops-unmatched-defname`. `jawa/faction_name_set` silently drops a requested defName that matches no faction in the world, and replies 0 changed / 0 refused with success, against its own "a refusal is always reported" promise.
- Token lens: not applicable. No file in the unit calls a model.

## Skill friction

- The RimMandrake appendix says RimMandrake's own method (`src/RimMandrake/rimflow/roles/code_review.md`, `CODE_REVIEW_STANDARD.md`) decides wherever it differs from this skill. This review followed the brief and the skill and did not read those two files (COULD NOT LOOK on any rule they add). Following the appendix, every unproved concern is polish rather than an unverified `measure` Problem.
- "Provably dead code is a Problem" puts a one-line repeated guard (`flowworks-run-guard-checked-twice`) at the same class as a broken promise. The rank order keeps it last, but the verdict-line count reads as 3 Problems of equal weight.
- `location.file` is required, so a finding that spans the unit (`invokeasync-without-cancellation-token`, 26 sites in 11 files) has to name one file. The finding's text carries the real scope.
