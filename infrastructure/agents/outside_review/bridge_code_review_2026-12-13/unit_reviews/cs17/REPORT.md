# Code review: RimMandrake Bridge unit cs17: 16 files under /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools (JawaBench TPS sampler and settings, zone/bill/royalty tools, FlowWorks pulse/rect/pit tools, health core, diagnostic tools, shade probe, fire journal, first-exception core, targeter pick, awareness proof, init line, and the RunLifeCycle, Gates, Deviation and TpsMath self-test harnesses)

- Level and mode: standard, repo
- Reviewer and date: Claude Opus 5.5, bridge-scan unit subagent cs17, 2026-12-12
- Who waits: an agent driving the live game through rimbridge_client.py: one tool call, 30 s default socket timeout (rimbridge_client.py line 1126); every ctx.MainThread.InvokeAsync body freezes the game for its whole length
- Who waits: live proof scripts that judge tool fields (pit_exposure_live.py, validation_v2.py, concept_scenes.py, reload_check.py): one verdict per run
- Who waits: the game's own main thread: the TPS sampler's Root.Update and TickManagerUpdate hooks, every frame
- Who waits: the offline self-test runners (selftest_run_life_cycle.py, selftest_scene_gates.py, selftest_deviation_record.py): one gate run per change
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a tool field, verdict or description that a named caller (a live proof script, a recorded check, or an agent reading the Description) acts on wrongly in ordinary play, or a main-thread cost counted against the 30 s call budget; a traced path whose reachability or size is not yet shown is polish naming the missing evidence (RimMandrake returns unproved concerns as polish), and a finding moves up when a caller is shown to act on it.
- Polish/pedantic line: Polish has a plausible effect on a later caller, a reader of a tool result or the next editor (a stale comment, a field that can never vary, a silent dropped row); a choice with no effect on any result or reader, such as a dropped optional field another tool keeps or a harness line that its runner still reads correctly, is pedantic.

**Verdict: 2 Problems to act on, 0 declined Problems for a decision, 0 open questions, 11 polish lines (none acted on alone), 3 pedantic.**

## Coverage

- Read: all 16 files of /Users/mandrake/ClaudeWork/scratch/bridge-scan/units/cs17.txt, whole (5,525 lines); callees and consumers traced outside the unit: FlowWorks/Source/RM_MapComponent_Excavation.cs (DoPulse, FinishPulse, ContinuePulse, DepthAt, IsSourceCell, scheduler lines 2905-2955), FlowWorks/Source/RM_FlowKernel.cs BeginPulse, JawaBenchTpsWriter.cs ArchiveLog/ArchiveLogNow, JawaBenchTpsMath.cs WindowRing and constants, JawaBenchFirstException.cs report tool, JawaBenchCacheTools.cs world_cache_audit, JawaBenchHostileTools.cs world_tile_cache_reset, FlowWorks/northstar/pit_exposure_live.py (verdicts, pit sampling), validation_v2.py pit rows, Utils/reload_check.py, bridgetools/selftest_deviation_record.py, the grep of selftest_run_life_cycle.py and selftest_scene_gates.py pass logic; promise sources: skills/rimbridge-companion/SKILL.md sections 2-3 and references/traps.md, the reference files of the code-review-standard skill named in the brief
- Ran: read-only greps and git log over /Users/mandrake/dev/RimMandrake (git log -S"fillRaw =" on JawaBenchFlowWorksPulseTools.cs; consumers of fillRaw, getterDisagreements, tile_cache_audit, repeats); no self-test was run: `which dotnet` found no .NET SDK on this Mac, and every harness in the unit needs one
- COULD NOT LOOK: RimBridgeServer.Sdk ctx.MainThread.InvokeAsync behaviour when no CancellationToken is passed and the caller's request times out; the SDK source is not in the repo; read the SDK (or decompile RimBridgeServer.dll) for what a token-less InvokeAsync does on client timeout; per-pulse main-thread time of jawa/flowworks_pulse on the maps its callers use (count=30 and count=60 in concept_scenes.py and scenarios_map.py); no live game run under a read-only brief; time one call per map with the game up; decompiled RimWorld 1.6 claims quoted in the unit (ThingFilter Notify_SettingsChanged callback, Targeter.ProcessInputEvents order of action and StopTargeting, HealthCardUtility.CreateSurgeryBill, Pawn_RoyaltyTracker favor clamps); no decompile in ~/dev or ~/checkout; read them through RimSage; the four self-test harnesses' pass or fail today; no dotnet on this Mac; run selftest_run_life_cycle.py, selftest_scene_gates.py, selftest_deviation_record.py and selftest_tps_record.py on a machine with the SDK; JawaBenchTpsTier.WindowFields / Status, JawaBenchTpsProfiler.TakeWindowFields and JawaBenchSessionHealth.Fields, which Report and Emit call (outside the unit, not read); whether any nests a "state":"run" or "ratio": key that Report's substring scan would pick up first

## Problems

### pit-report-promises-fillraw-it-no-longer-sends

- Reason and action: promise-not-kept, **return**
- Where: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksPulseTools.cs`:434-440, 549-556 (`FlowWorksPitReport`)
- Promise: "ResultDescription of jawa/flowworks_pit_report: "success, cell, mapId, depthRaw, fillRaw, isSuperdeep, ...""
- Concrete case: A pit_exposure_live.py run in which overnight rain fills open pit A (the case its line 314 comment records from run 8, 2026-11-11): every pit_report lacks fillRaw, fillA is stored as None, the 'not a dry full-depth pit' guard never fires, and row PEX_A2_open_pit_tracks_noon is judged on a flooded pit instead of reading UNMEASURED SITE. validation_v2.py line 2391 also prints 'fill None' for every pit row.
- Evidence: source-trace, Read the tool's ResultDescription (line 435) and its result object (lines 549-580): fillRaw is promised, never set; waterDl is set and not promised. git log -S"fillRaw =" shows commit 8734f51181 (2026-11-13, 'WIP FlowWorks: one water number - FillAt ... deleted') removed it. Traced the consumer pit_exposure_live.py: line 468 keeps only non-None fillRaw, so fs is always [], line 470 stores None, and line 109's dry-pit test `s.get("fillA") not in (0, None)` treats None as dry.
- Why this class and action: Returned, not fixed in one file: the false verdict lives in the consumer, and the field name is a shared interface between the C# tool and two Python callers.
- Smallest fix: Replace fillRaw with waterDl in the ResultDescription, and change pit_exposure_live.py lines 468-470 (and validation_v2.py line 2391) to read waterDl, treating a missing field as unread rather than dry.
- Cost of the change: touches several-files; revert-commit; regression risk: selftest of pit_exposure_live verdicts() feeds recorded JSON (its docstring says so); that recorded JSON may carry fillRaw from before 2026-11-13 and would need a waterDl copy, so the selftest can go red and should be seen red on a planted None first.

```
"success, cell, mapId, depthRaw, fillRaw, isSuperdeep, pitWidth, hasLadder, hasSpikes " +
...
                    depthRaw = (int)dg[ci],
                    waterDl = (long)wdlAt.Invoke(comp, new object[] { c }),
...
(pit_exposure_live.py:468) fs = [r.get("fillRaw") for r in reps if r.get("fillRaw") is not None]
(pit_exposure_live.py:109) or s.get("fillA") not in (0, None) or s.get("fillB") not in (0, None)]   # a dry pit, full depth
```

### tile-cache-audit-says-every-disagreement-but-skips-temperatures

- Reason and action: promise-not-kept, **fix**
- Where: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDiagnosticTools.cs`:169-176, 250-256, 268-272 (`TileCacheAudit`)
- Promise: "jawa/tile_cache_audit Description: "Compare a tile's RAW fields against the CACHED values the UI actually reads, and report every disagreement", naming cachedMinTemp and cachedMaxTemp among the caches."
- Concrete case: jawa/world_tile_set temperature=-40 on a tile whose cachedMinTemp is already populated, then jawa/tile_cache_audit tiles=<that tile>: disagreements 0, unexplainedStale 0 and 'No unexplained disagreement', while Tile.MinTemperature still returns the old value; reload_check.py prints 'UNEXPLAINED STALE=0' for that world.
- Evidence: source-trace, Read TileCacheAudit lines 214-256: hillinessLabelCached is compared with t.hilliness; cachedMinTemp and cachedMaxTemp are only counted as populated (temperatureCachePopulated) and never compared with anything. Read the consumer Utils/reload_check.py lines 158-160, which prints 'UNEXPLAINED STALE=' from unexplainedStale, and JawaBenchHostileTools.cs lines 19 and 89-93, which state that a retiled temperature needs these caches reset.
- Why this class and action: Classed Problem rather than polish because a recorded check (reload_check.py) prints the field as the stale-cache verdict; a reader who reads 'label' in the note narrowly may judge it polish.
- Smallest fix: Say in the Description and the note that temperature caches are counted, not compared, and point at jawa/world_cache_audit includeTemps=true for them (a Description edit in this one file).
- Cost of the change: touches lines; revert-commit; regression risk: Description text only; selftest_tool_metadata.py reads Descriptions for tool names and is unaffected unless the new text names a tool by a partial prefix (rule 9: write jawa/world_cache_audit in full).

```
"Compare a tile's RAW fields against the CACHED values the UI actually " +
"reads, and report every disagreement. " +
"🔴 Tile caches `hillinessLabelCached`, `cachedMinTemp` and `cachedMaxTemp` " +
...
                        if (fMin.GetValue(t) != null || fMax.GetValue(t) != null) tempCached++;
...
                        : "No unexplained disagreement. Every populated label matches its raw field " +
```


## Polish (reported once, not acted on alone)

- **flowworks-pulse-abandons-a-pulse-in-flight** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksPulseTools.cs`:274-280 (`FlowWorksPulse`): DoPulse is invoked without first finishing a scheduled pulse still in slices, which the scheduler always does; BeginPulse then drops that pulse's sink tally. Owed: PulseInFlight read at call time on a paused map. (classed: Path traced (BeginPulse zeroes sinkDrained; FinishPulseSlices is what adds it to sinkTransferredTotal); reachability unshown, so polish per RimMandrake. Smallest fix: one finishPulse.Invoke before the loop.)
- **flowworks-pulse-moves-sheet-water-once-per-call** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksPulseTools.cs`:180-185 (`FlowWorksPulse`): DoPulse runs the sheet pulse only when sheetPulsedFor != pulseDueTick and the tool never advances pulseDueTick, so N tool pulses move spilled water at most once, unlike N scheduled pulses the Description says it equals. (classed: Polish until a caller is shown pulsing with a sheet standing (concept_scenes.py, scenarios_map.py are the candidates).)
- **main-thread-calls-without-cancellation-token** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksPulseTools.cs` (`FlowWorksPulse, FlowWorksExcavationRect, FlowWorksPitReport`): 14 InvokeAsync calls in the unit pass no cancellationToken (FlowWorks 3, Diagnostic 4, ShadeProbe 1, ZoneTools 5, TpsTestBlock 1) against the skill's 'always pass' rule; flowworks_pulse runs up to 500 whole pulses in one.
- **excavation-rect-getter-disagreements-can-never-be-nonzero** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksPulseTools.cs`:389 (`FlowWorksExcavationRect`): getterDisagreements counts d>0 rows where DepthAt differs from the raw byte, but DepthAt returns the raw byte whenever it is nonzero (Excavation.cs 1386-1389), and the ResultDescription still names the deleted fEff. (classed: No caller reads getterDisagreements (repo grep); a field that cannot vary misleads the next reader.)
- **first-exception-repeats-stuck-at-one** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFirstExceptionCore.cs`:61-77 (`Tap.Note`): Repeats grows only for entries in _byKey (kept exceptions), so firstError.repeats, and a window's firstException that repeats a session key, always read 1 however often they recur. (classed: No Python caller reads repeats for jawa/first_exception (repo grep).)
- **fire-journal-drops-unreadable-rows-uncounted** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFireJournal.cs`:97-100 (`JawaBenchFireJournal.Post`): not handled: a Fire whose row throws is dropped with no counter, so a journal built to count fires can undercount silently; overwritten counts only ring evictions.
- **pit-report-component-cap-and-missing-isjumper-unflagged** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksPulseTools.cs`:494, 529 (`FlowWorksPitReport`): not handled: the D=4 walk stops at 4000 cells with no truncated flag (lipCells undercounted), and a missing IsJumper reads as jumper=false, against design rule 11's 'never 0 or false'.
- **anomaly-knowledge-nowhere-to-go-message-incomplete** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchZoneTools.cs`:660-663 (`AnomalyKnowledge`): The 'nowhere to go' message fires only when there is no project and no overflow category; an overflow category with no project, or an already-finished project, still reads 'applied' with success=true. (classed: No Python caller found for jawa/anomaly_knowledge; the before/after knowledge fields still show the truth.)
- **init-comments-still-call-the-initializer-lazy** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchInit.cs`:118-124, 164-166 (`Announce`): The comments say the initializer fires on the first jawa/ call and that events before it are not recorded, but the header (lines 27-31) measures it firing at game load since 2026-10-10.
- **tps-constructor-logs-error-before-autoopen-suppressor** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsSampler.cs`:900-909 (`JawaBenchTpsTools..ctor`): not handled: a throwing InstallSaveHook calls Log.Error before JawaBenchLogAutoOpenSuppress.Install runs, so in dev mode that one error can auto-open the log the owner asked to keep closed.
- **tps-report-can-install-sampler-off-main-thread** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsSampler.cs`:986 (`TpsReport`): not handled: if the registration constructor never ran, Install('tool-call') patches Harmony and reads Unity's consoleLogPath on the bridge thread, outside InvokeAsync; no ordinary start reaches it today.

## Pedantic (3, never acted on)

- prioritized-work-drops-paused-during-wait; shade-probe-present-changes-type-with-no-map; deviation-harness-failure-line-lacks-fail-word
