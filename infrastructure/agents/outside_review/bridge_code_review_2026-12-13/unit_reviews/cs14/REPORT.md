# Code review: Bridge unit cs14: 16 files under /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/ (JawaBench.BridgeTools Render, Artboard, Gravship, Calm, Ideo, Vehicle, GatesCore, TypeVisibility, WorldArgsCore, CompTimingCore; selftest units AwarenessSelfTest/UnitsVitals, TpsMathSelfTest/UnitsWriter and UnitsHeartbeat, StaticCallArgsSelfTest/Program, LiveToolsSelfTest/UnitsCanonicalGuard, CondSelfTest/Program)

- Level and mode: standard, repo
- Reviewer and date: Claude Opus 5.5 subagent (bridge-scan unit cs14), 2026-12-12
- Who waits: a game-driving agent on each [Tool] call over GABP; every InvokeAsync lambda runs on RimWorld's main thread, so its whole run is a game stall
- Who waits: jawa/artboard_capture's caller waits off-thread up to timeoutMs (clamped 1000..120000 ms) for the render coroutine
- Who waits: the Python selftest drivers (selftest_static_call_args_core.py, selftest_conds_vectors.py and the TpsMath/Awareness/LiveTools harnesses) on each run, through dotnet
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a wrong result, false report or false Description sentence that a game-driving agent receives on an input the game or a repo call produces, or a main-thread stall a waiter notices, traced in the cited lines; a failure the promise does not name (a throw mid-call, a mod update renaming a member) is polish by RimMandrake's rare-failure rule, and a cost with no measured size is polish.
- Polish/pedantic line: Polish has a plausible effect on a later call, on a reader of the payload or on the next editor of the tool; a name, an indent or an equivalent construct with no effect on any call or reader is pedantic.

**Verdict: 2 Problems to act on, 0 declined Problems for a decision, 1 open question, 13 polish lines (none acted on alone), 4 pedantic.**

## Coverage

- Read: JawaBench.BridgeTools/JawaBenchRenderTools.cs (1229 lines, whole); JawaBench.BridgeTools/JawaBenchArtboardTools.cs (757, whole); JawaBench.BridgeTools/JawaBenchGravshipTools.cs (540, whole); JawaBench.BridgeTools/JawaBenchCalm.cs (478, whole); AwarenessSelfTest/UnitsVitals.cs (295, whole); JawaBench.BridgeTools/JawaBenchIdeoTools.cs (376, whole); JawaBench.BridgeTools/JawaBenchVehicleTools.cs (373, whole); JawaBench.BridgeTools/JawaBenchGatesCore.cs (296, whole); JawaBench.BridgeTools/JawaBenchTypeVisibilityTools.cs (269, whole); JawaBench.BridgeTools/JawaBenchWorldArgsCore.cs (247, whole); TpsMathSelfTest/UnitsWriter.cs (191, whole); StaticCallArgsSelfTest/Program.cs (167, whole); JawaBench.BridgeTools/JawaBenchCompTimingCore.cs (152, whole); LiveToolsSelfTest/UnitsCanonicalGuard.cs (73, whole); TpsMathSelfTest/UnitsHeartbeat.cs (42, whole); CondSelfTest/Program.cs (24, whole); promise sources: skills/rimbridge-companion/SKILL.md (whole), its references/traps.md, skills/rimbridge/SKILL.md (by grep), src/RimMandrake/rimflow/roles/code_review.md lines 55-115; callers and helpers traced outside the unit: Utils/artboard/live.py 140-180, bridgetools/prove_gravship.py 280-320, JawaBenchTerrainTools.cs Fail and DefSuggestions, JawaBenchMapTools.cs TryRot, JawaBenchWorldEdit2.cs 336-348, JawaBenchExportTools.cs 60-80, JawaBenchTpsWatchdog.cs FrameEnded/NoteTicks/heartbeat fields, JawaBenchGameCompTiming.cs Tick(), Utils/selftest_static_call_args_core.py
- Ran: grep counts of MainThread.InvokeAsync sites and of sites passing a token in the five tool files (22 sites, 1 with a token); repo-wide reference searches for callers of jawa/thing_screen_rects, jawa/anomaly_containment, jawa/vehicle_components, jawa/artboard_stage, jawa/gravship_land, jawa/type_visibility and for doNegativeOutcome; which dotnet dotnet.exe: neither is on this Mac, so no C# harness in the unit could be run
- COULD NOT LOOK: pass/fail of the six selftest harnesses in the unit; dotnet is absent on this Mac and the brief bars builds; run each Python selftest driver on Archmagi; the RimWorld 1.6 order of CellRect enumeration and GenAdj.OccupiedRect's offset for odd sizes; no decompiled source on this Mac; read both in RimSage (needed by thing-screen-rects-drops-multicell-things); whether RimBridgeServer.Sdk cancels a tool's CancellationToken when the client times out or disconnects; SDK source not on this Mac; read the SDK's dispatcher or log a token state in a stalled call; main-thread time of jawa/artboard_capture's ReadPixels and EncodeToPNG at the 8192 px cap; needs a live game; time one 8192x8192 capture with the TPS watchdog running

## Problems

### type-visibility-not-found-hides-load-failure

- Reason and action: false-report, **fix**
- Where: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTypeVisibilityTools.cs`:151-152, 204-206 (`TypeVisibility`)
- Promise: "Description: 'Names the assembly, says whether its GetTypes() throws and what the loader exceptions are'; ResultDescription: 'verdict - a plain sentence naming which of the known mechanisms the readings are consistent with, or inconclusive'"
- Concrete case: typeName names a class whose base class or field type lives in a DLL absent from the mod list: its assembly's GetTypes() throws, Types[i] is null for that class, the walk skips the assembly and discards its loader messages, and the reply is success:true, assemblyFound:false, getTypesThrew:false, loaderExceptions:[], verdict 'NOT FOUND anywhere ... Check the name' - while the class is in a loaded assembly and the loader exceptions name the missing DLL
- Evidence: source-trace, traced TypeVisibility lines 115-165 and 203-206: loader messages are collected per assembly but kept only when FindType hits; a type that itself failed to load is null in ReflectionTypeLoadException.Types (documented .NET behaviour, the same null the file's own line 18 quotes vanilla filtering), so no assembly hits and the NOT FOUND verdict prints with getTypesThrew false and no loader exceptions
- Why this class and action: a diagnostic with occasional manual use, but a wrong answer on the input class it exists for (a mod type broken by a missing reference) poisons the decision it serves; classed by harm, not by call rate
- Smallest fix: keep the first assembly whose GetTypes threw (name, mod, loader messages) even with no hit, and when target is null but some assembly threw, report those and a verdict that the type may be one that failed to load instead of NOT FOUND
- Cost of the change: touches function; revert-commit; regression risk: no test covers this tool; a live probe on a type with a missing dependency is the only check

```
                    var hit = types == null ? null : FindType(types, wanted);
                    if (hit == null) continue;
...
                verdict = "NOT FOUND anywhere - the type is in no running mod's loaded assembly. " +
                          "Check the name, and check the assembly actually deployed.";
```

### gravship-launch-negative-outcome-description-false

- Reason and action: page-or-test-wrong, **fix**
- Where: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGravshipTools.cs`:290-293, 329 (`GravshipLaunch`)
- Promise: "quality parameter: 'a real negative outcome only ever happens if it was already set on the engine's launchInfo before this call.'"
- Concrete case: a caller sets engine.launchInfo.doNegativeOutcome=true (jawa/comp_set or static_call) to test a bad landing, then calls jawa/gravship_launch dryRun=false as the description invites: line 329 overwrites launchInfo, jawa/gravship_land then applies no LandingOutcomeDef, and negativeOutcome comes back null with no word that the flag was discarded
- Evidence: source-trace, read the quality parameter description at line 293 against line 329, which replaces engine.launchInfo with doNegativeOutcome=false on every real launch; GravshipLand line 476 reads that flag; repo search found doNegativeOutcome set only to false (here and ArmorerProbe.cs:377)
- Why this class and action: RimMandrake reason 3 (the page itself is wrong): companion design rule 3 makes the Description the place callers read a tool's traps; no current caller acts on it, which is why it ranks below the false report
- Smallest fix: change the sentence to say the launch always sets doNegativeOutcome=false (a negative outcome needs a vanilla ritual launch); or keep an existing launchInfo.doNegativeOutcome when one is set
- Cost of the change: touches lines; revert-commit; regression risk: a Description-only edit changes no behaviour; build.py's tool-metadata census reads names, not descriptions

```
                "outcome only ever happens if it was already set on the engine's launchInfo before this call.")] float quality = 1f,
...
                engine.launchInfo = new LaunchInfo { quality = Mathf.Clamp01(quality), doNegativeOutcome = false };
```


## Open questions (a measurement comes before any fix)

- **thing-screen-rects-drops-multicell-things** (wrong-result, unverified) at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchArtboardTools.cs`:733-738 (`ThingScreenRects`): The dedup is marked before the Position filter, so any multi-cell thing first met at a cell other than its Position is dropped from the list without a word. Needed: read CellRect's enumerator and GenAdj.OccupiedRect in RimSage for 1.6 (Position as centre of odd footprints), or call jawa/thing_screen_rects on a rect holding one spawned 3x3 building and compare with jawa/list_things; the smallest fix is to test Position before seen.Add
  Why this class: unverified because the footprint-centre convention was not read here; no repo caller calls the tool (design/RimMandrake/rich_screenshot_art_prereview.md lists it as optional); under RimMandrake's six-field mapping this unproved Problem returns as polish

## Polish (reported once, not acted on alone)

- **invokeasync-without-cancellation-token** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGravshipTools.cs`: not handled: 21 of 22 InvokeAsync calls in this unit pass no token (traps.md says always pass it), so a write queued while frames are stopped may run after its caller gave up. (classed: the tools in RenderTools do check the captured token at lambda start; the harm needs a stalled main thread and a retry, a rare failure)
- **artboard-stage-mutates-before-refusal** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchArtboardTools.cs`:158-233 (`ArtboardStage`): killHostiles runs before the ground-def and player-pawn checks, and phase=all clears the ground before ops are parsed or counted, so a refused call has already changed the map. (classed: the refusing inputs (a typo'd ground def, phase=all with no ops, over 4096 ops) come from no repo caller; a player pawn in clearRect is plausible but only hostiles the caller asked to kill are lost)
- **artboard-stage-all-success-ignores-ground** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchArtboardTools.cs`:211-213, 268-271 (`ArtboardStage`): With phase=all, success counts only op refusals and ignores ground.refusedCells (cells left excavated); documented as 'every op ok', but no repo caller uses phase=all to show it is read right.
- **anomaly-containment-mutates-before-refusal** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRenderTools.cs`:494-519 (`AnomalyContainment`): containmentMode and studyEnabled are written before the studiable and studier checks, so a forceStudy call refused for a missing studier has already changed the entity; no repo caller calls the tool.
- **gravship-land-pause-claim-not-enforced** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGravshipTools.cs`:364 (`GravshipLand`): The Description says the game 'is left PAUSED', but nothing in the tool pauses; it leaves the speed as it was, which is paused only because prove_gravship.py steps ticks while paused. (classed: true for every repo caller today; false only for a caller that unpaused to wait out the travel leg)
- **gravship-land-marker-destroyed-before-placement** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGravshipTools.cs`:449-460 (`GravshipLand`): not handled: the marker is destroyed and landingMarker cleared before PlaceGravshipInMap, which is unguarded; a throw there leaves no marker to land from and the ship only in controller fields.
- **gravship-launch-fuel-burned-before-takeoff** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGravshipTools.cs`:329-338 (`GravshipLaunch`): not handled: launchInfo, tree clearing and ConsumeFuel run before an unguarded InitiateTakeoff; a throw there burns the fuel and reports only the exception, with no read-back of what changed.
- **vehicle-property-miss-reads-undamaged** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVehicleTools.cs`:307-313, 328-333 (`ReadComponents`): not handled: a missing HealthPercent property (a Vehicle Framework rename) gives rows of nulls with damagedCount 0 and worstHealthPercent 1.0, which read as undamaged, against the header's 'a miss REFUSES'.
- **pawn-portrait-stale-file-passes-read-back** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRenderTools.cs`:925-930 (`PawnPortrait`): A PNG already at 'path' passes the File.Exists read-back even if this write failed (the write-time stamp ArtifactTransfer got under c05.F16 is not applied here), and a size read error reports 0 bytes with success.
- **pawn-portrait-forcedirty-swallowed** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRenderTools.cs`:915 (`PawnPortrait`): not handled: forceDirty's SetDirty sits in catch {}, so the promised 'guarantee a fresh render' can silently fall back to a cached frame with no field saying so.
- **frame-finish-listing-error-swallowed** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRenderTools.cs`:221-236 (`FrameFinish`): not handled: catch {} around the result-cell listing returns success with an empty resultThings, which reads as 'nothing was built' (companion design rule 1: never catch {}).
- **artifact-ideo-id-and-name-matched-together** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRenderTools.cs`:740-745 (`ArtifactTransfer`): Ideo id and name substring are matched in one FirstOrDefault pass, so ideo='12' saves the first ideo whose name contains '12' when it is listed before ideo id 12.
- **artboard-capture-cap-stall-unmeasured** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchArtboardTools.cs`:628-670 (`ArtboardRenderNow`): COULD NOT LOOK: main-thread time of ReadPixels plus EncodeToPNG at the 8192x8192 cap; nothing bounds the stall below the cap and the Description does not name it.

## Pedantic (4, never acted on)

- return-placed-snake-case; launch-return-indent; contained-list-not-cleared; await-completed-task

## Rejected claims

- **calm-apply-restore-drops-lease** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalm.cs`:321-333 (`Apply`): on a fresh Apply renewal is minutes ?? _calmMinutes, never null, so line 333 re-blocks the lease after Restore; the Wild block is re-taken in the C.Wild step the same way

## Notes outside the rendered document

- Selftest units in this unit (UnitsVitals, UnitsWriter, UnitsHeartbeat, StaticCallArgsSelfTest, UnitsCanonicalGuard, CondSelfTest): read whole, no candidate survived. Their asserts name broken implementations (the writer's "fired and was retried" and "torn fragment reached the disk" checks, the static_call driver's unit-count floor). Whether they pass is COULD NOT LOOK: no dotnet on this Mac.
- Pure cores (GatesCore, WorldArgsCore, CompTimingCore) and JawaBenchCalm: no Problem found. One Calm candidate was rejected (see Rejected claims).
- RimMandrake mapping (references/project-appendices.md): the open question `thing-screen-rects-drops-multicell-things` goes back to RimMandrake as polish, with its missing evidence named, until the RimSage read or the live probe settles it.
- Outcome ledger: none written. Nothing is settled under done=report.

## Skill friction

- The brief asks for "mode repo", but the unit is a fixed list of 16 files. `repo` was the nearest mode, and coverage is the file list.
- The RimMandrake appendix says "the measure is `CODE_REVIEW_STANDARD.md` at the repo root". No such file exists in `/Users/mandrake/dev/RimMandrake` (checked with `ls`). The method file `src/RimMandrake/rimflow/roles/code_review.md` exists and was used.
- The output format has no slot for an engine-convention dependency (the footprint centre of an odd-sized Thing) that blocks a verdict when no decompiled source is on the machine. It went into `could_not_look`.
