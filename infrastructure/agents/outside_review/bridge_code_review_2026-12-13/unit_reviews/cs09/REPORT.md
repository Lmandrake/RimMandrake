# Code review: Bridge unit cs09: 15 files under /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/ (13 JawaBench.BridgeTools companion files, TpsMathSelfTest/UnitsStallLoop.cs, ForceSelfTest/WorkOrderFixture.cs)

- Level and mode: standard, repo
- Reviewer and date: Claude Opus 5.5 subagent (bridge-scan unit cs09), 2026-12-12
- Who waits: an agent driving a live RimWorld over GABP: each [Tool] body runs on the game's main thread, so its cost is a frame hitch for the whole game; the agent waits seconds per call
- Who waits: Python scene and verdict code (playtest_runner.py, FlowWorks/northstar/*.py, WreckedMachines/validation.py) that acts on the replies and exits 0/1 on them
- Who waits: the offline selftests (selftest_tps_record.py, the TpsMathSelfTest and ForceSelfTest console builds), run by hand or by a test lane
- Done means: report; findings only
- Token lens: applied; the program calls a model
- Problem/polish line: A Problem is a reply or verdict that a caller in the repo acts on and that is wrong in ordinary bridge use (a scene green on a named broken build, a field whose words its reader trusts and that reads false), or provably dead code; a cost is a Problem only on a recurring main-thread path with a measured size, so costs on test-only or manual tools without a timing, and harm only on inputs no call site produces, are polish.
- Polish/pedantic line: Polish has a plausible effect on a caller's reading, a scene's failure message, a frame hitch someone could notice, or the next editor of the tool; a wording, message shape or code shape with no effect on any reply or reader is pedantic.

**Verdict: 3 Problems to act on, 0 declined Problems for a decision, 0 open questions, 14 polish lines (none acted on alone), 3 pedantic.**

## Coverage

- Read: all 15 unit files, whole: JawaBenchFlowWorksPlaytestScenes.cs (1215 lines), JawaBenchWreckTools.cs, JawaBenchTpsMath.cs, JawaBenchFlowWorksNorthstarTools.cs, JawaBenchVitalsTools.cs, JawaBenchTradeExecuteTools.cs, JawaBenchRandTrace.cs, JawaBenchMapCompTiming.cs, JawaBenchFishingTools.cs, JawaBenchTradeProbeTools.cs, JawaBenchDefExtensionTools.cs, JawaBenchOracleTools.cs, JawaBenchCalmCore.cs, TpsMathSelfTest/UnitsStallLoop.cs, ForceSelfTest/WorkOrderFixture.cs; promise sources: skills/rimbridge-companion/SKILL.md and references/traps.md; tool Description/ResultDescription strings; callees and callers read to trace claims: JawaBenchFlowWorksPlaytest.cs 236-252 and 390-392, JawaBenchWreckReadsCore.cs refusals, JawaBenchSafetyCore.cs 100-170, JawaBenchSceneTick.cs 97-126, JawaBenchVitalsCore.cs AdvanceRefusal, FlowWorks/Source RimMandrakeFlowWorksMod.cs 36-60 and 558, RM_EngineSwitch.cs, RM_MapComponent_Excavation.cs 2890-2915, FlowWorks/northstar/playtest_runner.py verdict/mark/main, extensions.py 799-830, pond_pump.py 110-116 and 190-325, WreckedMachines/validation.py processor_fill calls, ledger events and closed item FLOWWORKS_SLUICE_TWO_DOORS_1
- Ran: nothing of the code under review: no game, no build, no selftest (done=report, read only); only grep/sed reads and review_findings.py lint
- COULD NOT LOOK: main-thread wall time of jawa/thing_set_sample at runs=2000, jawa/flowworks_set_active_fluid's per-cell scan and the river scene's whole-map scan; no live game in this review; a timed call on ArchSmall; whether RimBridgeServer.Sdk drops a queued InvokeAsync body when the client's call is cancelled or times out; SDK source not read; read the SDK's MainThread dispatcher; vanilla 1.6 TradeDeal/TradeUtility source behind the trade_execute affordability pre-check; no decompiled source on this machine; read it through RimSage

## Problems

### sluice-scene-still-expected-fail

- Reason and action: promise-untested, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksPlaytestScenes.cs`:688-691 (`ScnSluice`)
- Promise: "owner ruling 2026-10-06, quoted in the scene's own evidence (line 614): "sealed sluice gate holds liquid when shut, passes when open; grate gate always passes""
- Concrete case: Revert the sealing (RM_FlowDoorRules.SealsLiquid always false, the pre-2026-10-07 code the closed item describes): sluice_shut passes liquid, sealedFailed=true, unexpected stays empty, the scenario is FAIL with expectedFailUntil set, PlaytestVerdict and playtest_runner both return XFAIL, and the runner exits 0. The one live check of a built, closed promise is green on the build that breaks it.
- Evidence: source-trace, read ScnSluice 676-691, PlaytestVerdict in JawaBenchFlowWorksPlaytest.cs 247-250, playtest_runner.py verdict()/mark() and its exit at line 320; the ledger shows FLOWWORKS_SLUICE_TWO_DOORS_1 implemented at f056d3012216 and verified 2026-10-07, the item is in items/closed/, and its own follow-up note says to remove the expectedFailUntil
- Why this class and action: a stale expected-fail marker is the decider of the scene's verdict, so it is a test that cannot fail, not a wording slip
- Smallest fix: delete the QSetExpectedFail call at line 688 and the else-if message's 'expected until ... is built' clause, so a shut sluice that passes liquid is a plain FAIL; QSetExpectedFail at line 129 then has no caller and goes too
- Cost of the change: touches file; revert-commit; regression risk: no offline test covers ScnSluice; red first = a playtest run of the sluice scene against a FlowWorks build with SealsLiquid stubbed false must print FAIL (exit 1), not XFAIL

```
QSetExpectedFail(c, "FLOWWORKS_SLUICE_TWO_DOORS_1");
if (unexpected.Count > 0) { c.expectedFailUntil = null; c.Defect(...); }
else if (sealedFailed) c.Defect("shut sealed sluice passed liquid (ruled: holds) - expected until FLOWWORKS_SLUICE_TWO_DOORS_1 is built");
...
bool expected(string l) => !l.Contains("\"expectedFailUntil\":null");
if (scen.Any(l => St(l, "FAIL") && !expected(l))) return "FAIL";
...
if (scen.Any(l => St(l, "FAIL"))) return "XFAIL";
...
return 0 if final in ("PASS", "XFAIL") else 1
```

### engine-state-reports-setting-not-engine

- Reason and action: promise-not-kept, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksNorthstarTools.cs`:195-197, 219, 238 (`FlowWorksEngineState`)
- Promise: ""depthEngineEnabled (when false no pulse ever fires and nextPulseTick is frozen)""
- Concrete case: Game loaded with the engine on; an agent sets depthEngineEnabled=False through jawa/mod_settings_field (as prove_flowworks_pulse.py P4 does) with depthEngineLiveForTests off. The engine still runs on its load-time snapshot (DepthEngineActive=true) and pulses, but engine_state reports depthEngineEnabled=false; extensions.py then marks a window in which pulses ran UNMEASURED 'depth engine OFF ... nothing could pour'. The reverse (loaded off, setting switched on) reads true while no pulse fires.
- Evidence: source-trace, read FlowWorksEngineState 190-251, RimMandrakeFlowWorksMod.cs 42-49 (the setting applies on next load since b5d4d7cad3, 2026-10-22), RM_EngineSwitch.Resolve, the pulse gate at RM_MapComponent_Excavation.cs 2899 (reads DepthEngineActive), and the consumers extensions.py 824-826 and prove_flowworks_pulse.py 160-168 (toggles the setting mid-game without depthEngineLiveForTests)
- Why this class and action: the wrong reading is acted on by in-repo verdict code (wrong UNMEASURED cause), not only shown to a person; it never turns a FAIL into a PASS, which is why it ranks under the sluice finding
- Smallest fix: also read the static property DepthEngineActive and return it as depthEngineActive, and reword the description: depthEngineEnabled is the saved setting (next load), depthEngineActive is what the running engine obeys
- Cost of the change: touches file; revert-commit; regression risk: additive reply field; the offline fakes (water_scenes_mock.py, selftest_batch_reads.py) do not read it; moving extensions.py onto the new field is a separate change outside this unit

```
"depthEngineEnabled (when false no pulse ever fires " +
"and nextPulseTick is frozen), ..."
...
object enabled = settings.GetField("depthEngineEnabled", FwStatic)?.GetValue(null);
...
depthEngineEnabled = (bool)enabled,
```

### safe-advance-unreachable-null-return

- Reason and action: dead, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitalsTools.cs`:271, 276 (`SafeAdvance`)
- Concrete case: Complete search within SafeAdvance: the only assignment of waited is line 271 from timeoutMs, which line 216 has already proved >= 0, so the branch that would return a null reply (a success-less, field-less answer) can never run; a reader must still reason about a null reply from a stepper that moves the clock.
- Evidence: source-trace, read SafeAdvance 189-292: timeoutMs < 0 is refused at line 216 before any work, waited is a copy of timeoutMs, and no code between writes either; the search scope is the one function, since waited is a local
- Why this class and action: owner ruling 2026-12-12 makes provably dead code a Problem; it ranks last because it misleads a reader and changes no reply
- Smallest fix: delete line 276; keep the capture of timeoutMs only if the closure-scan comment needs a captured local, else delete line 271 as well
- Cost of the change: touches lines; revert-commit; regression risk: behaviour-preserving; build.py's closure_scan must still pass, since the comment says the capture keeps the lambda out of the shared <>c class

```
if (timeoutMs < 0) return Fail("timeoutMs must be >= 0 (0 = start and return at once; poll action=status)");
...
int waited = timeoutMs;     // captured on purpose (see above)
...
if (waited < 0) return null;
```


## Polish (reported once, not acted on alone)

- **processor-dryrun-still-adds** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWreckTools.cs`:355-365 (`ProcessorFill`): dryRun=true with add=true still calls ProcessStack.AddProcess, though dryRun promises 'Read only'; no call site combines them (validation.py 1420, 1502, 1564).
- **invokeasync-without-token** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTradeExecuteTools.cs` (`TradeExecute (and 16 more calls in 7 files)`): 17 InvokeAsync calls in 8 unit files pass no cancellationToken, against the companion skill's rule; harm (a timed-out trade_execute still runs) needs the SDK to honour the token.
- **mapcomp-cleanup-via-main-thread** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchMapCompTiming.cs`:163, 238: not handled: if frames stop for good, the report and unpatch awaits hang (the traps.md pattern) and Busy is never reset, so later calls are refused until restart.
- **northstar-reflection-unnamed-throw** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksNorthstarTools.cs`:97-106, 156, 242-246: Member reads outside FwField throw a bare NullReferenceException on a FlowWorks rename instead of the header's promised loud Fail naming the missing member.
- **ambig-seconds-next-window** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsMath.cs`:323 (`FrameAccumulator.Post`): When Pre closed a window this frame, a post-tick multiplier change adds the closed window's last run interval to the new window's AmbigS; bounded by one frame (the Python port does the same).
- **active-fluid-whole-map-scan** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksNorthstarTools.cs`:309: One reflective WaterDlAt invoke per map cell (62,500 on 250x250) in one main-thread call; rare, before first classification; unmeasured.
- **river-scene-whole-map-scan** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksPlaytestScenes.cs`:505 (`ScnRiver`): Usable() makes several reflection calls on every map cell in one frame before the river scene starts; test-only, no timing.
- **rand-trace-stack-per-draw** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchRandTrace.cs`:211, 221 (`DrawPost`): A StackTrace is built for every Rand draw for up to 600 traced ticks, slowing the game while tracing; test-only and bounded; unmeasured.
- **pump-scene-legacy-units-fallback** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksPlaytestScenes.cs`:399 (`ScnPump`): If RM_Volume.UnitsPerLevel is not found the scene quietly expects the legacy 5 units, so its failure names a wrong expectation instead of the missing constant.
- **trader-stock-pawn-destroy** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWreckTools.cs`:139-141 (`ThingSetSample`): Trader stock can hold generated pawns; whether Destroy on an unspawned generated pawn leaves world-pawn records across up to 2000 runs was not checked.
- **oracle-header-says-ungated** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchOracleTools.cs`:15-17: The header calls jawa/oracle_selftest ungated, but JawaBenchSafetyCore.cs 119 lists it test-only, refused under CAMPAIGN.
- **caravan-form-false-no-reason** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWreckTools.cs`:543 (`CaravanFormLoad`): success=false when no LordJob_FormAndSendCaravan results carries no error text naming why, so a caller cannot tell a refused start from a lord of the wrong kind.
- **pit-scene-pawns-left-unspawned** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksPlaytestScenes.cs`:838, 1086: not handled: when the pit site cannot be built, the two generated pawns were never spawned and QVanish skips them, so they stay in the world.
- **watchdog-unit-wall-clock** at `src/RimMandrake/bridgetools/TpsMathSelfTest/UnitsStallLoop.cs`:55-61: The wiring unit rests on real sleeps (2.5 s quiet, a 6 s wait for the dump), so a loaded test box can turn it red by timing alone.

## Pedantic (3, never acted on)

- trade-probe-maxrows-silent-default; droid-chassis-comment-wording; rand-trace-reply-shape

## Reviewer notes (added by hand after render)

- Token lens: applied, nothing found. The only model call in the unit is `jawa/oracle_test_ohm_letter` (`JawaBenchOracleTools.cs` 118-155), which asks the Oracle mod to start one `claude -p` child per tool call. It is test-only (refused under CAMPAIGN), it is called by hand from the Oracle validation walk, and it has no recurring caller. Token spend: COULD NOT LOOK; no run record of the child's weighted tokens was read.
- RimMandrake rules used: rare failures are classed polish (`project-appendices.md`, RimMandrake section). That is why the two `not handled:` lines (`mapcomp-cleanup-via-main-thread`, `pit-scene-pawns-left-unspawned`) are polish.
- Outcome ledger: no outcomes are settled yet. When they are, write `outcomes.jsonl` in this folder.
