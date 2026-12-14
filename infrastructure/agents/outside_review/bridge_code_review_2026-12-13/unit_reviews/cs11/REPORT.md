# Code review: unit cs11 of the RimMandrake Bridge: 16 files listed in /Users/mandrake/ClaudeWork/scratch/bridge-scan/units/cs11.txt

- Level and mode: standard, repo
- Reviewer and date: claude-opus-5.5 (cs11 subagent), 2026-12-12
- Who waits: an agent driving a live RimWorld over GABP, awaiting each [Tool] call; every InvokeAsync body runs inside one game frame, so its cost is a frame stall for the whole game
- Who waits: jawa/pawn_flight holds its caller up to timeoutSeconds (max 300 s) while polling the main thread every 50 ms
- Who waits: the scene tick core (SceneRun.OnTickEnd) runs at the end of every game tick of a scene run, on the main thread
- Who waits: the TPS sampler calls TpsExplained.Take once per frame from the TickManagerUpdate prefix
- Who waits: the offline self-tests (selftest_alloc_probe.py, selftest_patch_switch.py, the TpsMath harness) gate changes to the pure cores
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a wrong answer, a false PASS or a refusal that a named caller (a validation script, a CLI agent, a scene run, a self-test gate) acts on in ordinary operation on the mod lists this project runs, or a test that passes a named broken implementation of a stated promise; a shape no caller produces, a rare failure that is noticed and cheap to redo, or a cost no waiter can notice is polish, and a recorded run that hits it moves it across.
- Polish/pedantic line: Polish has a plausible effect on a later caller of the tool or the next editor of the file (a stale constraint in a header, success:true with no read-back, a duplicated parser, a status that lags); pedantic has none at all (a stale count in a comment, two main-thread hops where one would do).

**Verdict: 2 Problems to act on, 0 declined Problems for a decision, 2 open questions, 11 polish lines (none acted on alone), 2 pedantic.**

## Coverage

- Read: /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchIncidentTools.cs; /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchNorthstarTools.cs; /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlightTools.cs; /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCompanionProbeTools.cs; /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSceneTickCore.cs; /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDeepfireTools.cs; /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchMapModeTools.cs; /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchQuietSiteTools.cs; /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGates.cs; /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchForceCore.cs; /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHealthProfiler.cs; /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsExplained.cs; /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWaitCore.cs; /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/PatchSwitchSelfTest/Program.cs; /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/AllocProbeSelfTest/Program.cs; /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/TpsMathSelfTest/UnitsExplained.cs; traced outside the unit: JawaBenchWait.cs (whole), JawaBenchAllocCore.cs lines 1-80, JawaBenchForce.cs lines 300-375, JawaBenchTpsSampler.cs hook sites 140-152 and 540-650, JawaBenchModSettingsFieldTools.cs ResolveLiveType, JawaBenchGatesCore.cs GiveBack, JawaBenchSceneTick.cs TickEnd, JawaBenchHealthCore.cs Meter, Utils/rimbridge_client.py READ_ONLY_TOOLS and looks_read_only and the CLI guard, Utils/selftest_alloc_probe.py, bridgetools/selftest_patch_switch.py, TpsMathSelfTest/Units.cs Run, LuminousPigment WorkGiver_ApplyDeepfire.cs and validation.py consumers, Pyrelands/validation.py profiler consumers, design/specs/2026-11-23-bridge-v2/boundary.md (SCENE GATES, the force record, the trace LIMITS), skills/rimbridge-companion SKILL.md and references/traps.md
- Ran: python3 -I port of JawaBenchTpsExplained (Add, BeginScope, EndScope, RootPre, RootPost, Take), line for line: /Users/mandrake/ClaudeWork/scratch/bridge-scan/out/cs11/explained_port.py; RimBridge.looks_read_only over the unit's read tools, by importing Utils/rimbridge_client.py with no connection (read-only); reference searches (grep) for every public member and tool name the findings rest on, across src/, skills/, design/ and infrastructure/state/ledger
- COULD NOT LOOK: the RimBridge SDK's InvokeAsync and server cancellation semantics; no SDK source or decompile in this tree; read the SDK's MainThread dispatcher to see whether an unpassed token lets a queued body run after the client gave up; decompiled RimWorld 1.6 (the rimsage MCP tools are not in this session): whether AggressiveAnimalIncidentUtility.GetAnimalsCount draws Rand, the type of WealthWatcher.totalHealth, and whether MentalStateHandler.TryStartMentalState has overloads; read each with rimsage read_csharp_symbol; no dotnet on this Mac, so no C# self-test was built or run; the alloc and patch-switch harnesses run on Archmagi through winbuild; whether Prepatcher reloads the LuminousPigment assembly on the FULL and SHIP lists; jawa/running_mods assembly=RimMandrakeLuminousPigment on a FULL-list game gives matchCount; whether any production frame calls TpsExplained.Take while a scope is open that already holds stored frame intervals; a Player.log or sampler trace of a load with an async long event

## Problems

### alloc-tolerance-unit-misses-low-side

- Reason and action: promise-untested, **fix**
- Where: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/AllocProbeSelfTest/Program.cs`:45-51 (`CalJustOutsideTolerance`)
- Promise: "JawaBenchAllocCore.cs header: "PASS  |median(net) / expected - 1| <= Tolerance (10 %, the item's bar)"; the unit's own comment: "the bar is 10 %, both sides""
- Concrete case: The broken Verdict `return Ratio - 1.0 <= Tolerance ? Pass : Off;` (Math.Abs dropped) reads a counter that sees half the bytes (ratio 0.5) as PASS. All 14 units stay green: the only off-ratio units are 2.0 and 1.12 (both high, still OFF) and 0.92 (low, still PASS); no unit reads a low ratio outside the bar, and no MUTANTS entry removes the Abs. A Mono counter that under-reads is then marked trusted by Trusted() and its bytes-per-tick rows are low by that factor.
- Evidence: source-trace, read Calibration.Verdict (JawaBenchAllocCore.cs line 72), every unit in AllocProbeSelfTest/Program.cs and the MUTANTS list of Utils/selftest_alloc_probe.py; evaluated each unit by hand against the mutant; not run (no dotnet here)
- Why this class and action: the calibration verdict is read by the alloc probe's Trusted() and the live A1 judge, so the promise has a named reader
- Smallest fix: in CalJustOutsideTolerance add a third counter at 0.88 x exact that must read OFF, and correct the comment to 'high and low'; optionally add a no_abs mutant to selftest_alloc_probe.py
- Cost of the change: touches lines; revert-commit; regression risk: test-only change; selftest_alloc_probe.py runs the units and the mutants, so the new clause can be seen red by dropping Math.Abs in a scratch copy

```
// a counter reading 12 % high is OFF, 8 % high is PASS: the bar is 10 %, both sides
var hi = Cal(() => (long)(1.12 * GC.GetAllocatedBytesForCurrentThread()), A.LargePayload, A.LargeCount);
var ok = Cal(() => (long)(0.92 * GC.GetAllocatedBytesForCurrentThread()), A.LargePayload, A.LargeCount);
return hi.Verdict == A.Off && ok.Verdict == A.Pass ? null : hi.Render() + " | " + ok.Render();
...
return Math.Abs(Ratio - 1.0) <= Tolerance ? Pass : Off;
```

### unit-read-tools-classed-mutating

- Reason and action: promise-not-kept, **fix**
- Where: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/rimbridge_client.py`:854-856 (`READ_ONLY_TOOLS`)
- Promise: "skills/rimbridge-companion/references/traps.md: "A read-only tool whose name lacks a list_/get_ prefix must be added to READ_ONLY_TOOLS in src/RimMandrake/Utils/rimbridge_client.py, or the client refuses it as 'not read-only' (exit 3) and every caller reads UNMEASURED instead of FAIL"; the tools' own descriptions say "Read-only." / "READ-ONLY""
- Concrete case: `rimbridge_client.py --call jawa/manhunter_preview` (or jawa/glow_at, jawa/thing_ambient_temp, deepfire/glow_at, deepfire/comp_coats) exits 3 with REFUSING ... does not look read-only. Through the library the same reads take the mutating path: refused while another process holds the driver lock, refused when RIMBRIDGE_CALL_DEADLINE leaves under the minimum call room, refused after any earlier INDETERMINATE call, and a timed-out read is itself recorded INDETERMINATE, which then refuses every later mutation until reconciled.
- Evidence: runtime-measurement, imported Utils/rimbridge_client.py and called RimBridge.looks_read_only on each tool with {} params: jawa/glow_at, jawa/manhunter_preview, jawa/thing_ambient_temp, deepfire/glow_at and deepfire/comp_coats all return False (MUTATING); read the CLI guard at rimbridge_client.py lines 1897-1901 and the mutating branch at 1532-1640
- Why this class and action: the fix is one line in a file outside the unit; jawa/thing_read and jawa/comp_read are left out on purpose because they run caller-chosen getters, the same reasoning READ_ONLY_STATIC_CALLS applies to static_call, so their class is the owner's call
- Smallest fix: add jawa/glow_at, jawa/manhunter_preview, jawa/thing_ambient_temp, deepfire/glow_at and deepfire/comp_coats to READ_ONLY_TOOLS
- Cost of the change: touches lines; revert-commit; regression risk: Utils/selftest_bridge_evidence.py already asserts reads and mutations through looks_read_only; add the five names to its read list

```
READ_ONLY_TOOLS = ("jawa/companion_handshake", "jawa/running_mods", "jawa/map_info", "jawa/thing_graphic",
                   "jawa/thing_explain", "jawa/texture_memory", "jawa/pawn_get", "jawa/flowworks_excavation_report",
                   "jawa/flowworks_excavation_rect")
...
if not probe.looks_read_only(args.call, params) and not args.yes_i_know_this_is_live:
    print("REFUSING '%s': it does not look read-only. This drives a LIVE game.\n"
```


## Open questions (a measurement comes before any fix)

- **tps-explained-open-scope-double-counts** (wrong-result, reproduced, reachability unknown) at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsExplained.cs`:74-92 (`Take`): Take adds the open scope's span on top of stored intervals that lie inside that same open scope, so the 'union' counts their overlap twice; no unit tests an open scope that already contains stored frames. Reproduced: reproduced on a line-for-line Python port of JawaBenchTpsExplained (explained_port.py): scope opened at 0.5, waiting frames 0.0-2.0 and 2.5-2.8 stored, Take(2.9) returned 4.7 s for a 2.9 s interval; a second case, Take(3.0) returned 2.7 s where the union is 2.2 s. Needed: find whether any production frame reaches TickManagerUpdate's prefix while a long-event or save scope is open and a waiting frame was stored after the scope began (a sampler trace of a load with an async long event, or a hook-order read of Root.Update in 1.6); if it does, a unit with that order goes red first
  Why this class: the scope-spans-frames order is one the unit file itself models (T_ExplainedScopeSpansFrames), but Take with the scope still open was not shown to happen in a frame; inside RimMandrake an unproved concern returns as polish (project-appendices.md)
- **deepfire-binds-first-type-copy** (wrong-result, unverified) at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDeepfireTools.cs`:364-372 (`HarmonyLibTypeByName`): The four work-giver lookups take the first AppDomain copy of a LuminousPigment type, the exact bind the project's own ResolveLiveType was written to stop. Needed: on a FULL-list game, jawa/running_mods assembly=RimMandrakeLuminousPigment: matchCount above 1 makes the case; then call deepfire/debug_workgiver on a designated wall with a free colonist
  Why this class: the LuminousPigment north-star tier (luminouspigment_ns) carries no Prepatcher, so ordinary runs of its own script do not reach this; the FULL and SHIP lists do. Smallest fix if proved: call ResolveLiveType in HarmonyLibTypeByName (one function, and the misleading name can go with it); inside RimMandrake an unproved concern returns as polish

## Polish (reported once, not acted on alone)

- **invokeasync-without-token** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDeepfireTools.cs`: 26 of the unit's 32 InvokeAsync calls pass no cancellationToken (traps.md: always pass it); 13 of them (8 deepfire, comp_read/comp_set/thing_ambient_temp/static_call, world_map_mode) have no in-body check either. (classed: no case: whether an untokened call outlives its caller depends on SDK code not in this tree)
- **profiler-status-lags-expiry** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHealthProfiler.cs`:122,170 (`Report`): Report() prints Status 'running' after expiry until a hooked method is next called; the counts stay true (any call flips it to expired), but the word misleads a reader.
- **gate-hooks-fail-open-uncounted** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGates.cs`:213,225,242: not handled: a throw inside a gate's Decide returns true from the catch, so the attempt runs uncounted, against the page's 'every attempt that reaches the gate is counted'.
- **deepfire-success-without-readback** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDeepfireTools.cs`:124-286: add_coat/remove_coats report success:true with coatsBefore==coatsAfter on a refusal, and force_apply_job/designate/paint_building never read the effect back (design rule 2; the callers check it themselves).
- **deepfire-tools-duplicate-generic** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDeepfireTools.cs` (`DeepfireGlowAt, DeepfireDebugWorkGiver`): deepfire/glow_at duplicates jawa/glow_at (plus VisualGlowAt) and deepfire/debug_workgiver duplicates the generic work-giver probe; both have live callers, so none is dead.
- **mapmode-stale-prefix-warning** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchMapModeTools.cs`:60-62: The header says build.py scans for jawa/ literals and a partial mention refuses a deploy; SKILL rule 9 records build.py reads only real [Tool] names since 2026-09-06.
- **trycelllocal-duplicates-trycell** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchIncidentTools.cs`:970-979: TryParseCellLocal is a copy of JawaBenchSimTools.TryParseCell with a different error text; the next fix to one will miss the other.
- **pawn-flight-timeout-below-maintain** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlightTools.cs`:335-338: maintainTicks allows 60000 but timeoutSeconds caps at 300 and the window runs at Normal speed (~60 tps), so any maintainTicks above ~18000 always ends 'timeout'; callers use 200.
- **manhunter-preview-count-outside-push** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchIncidentTools.cs`:1018-1028: GetAnimalsCount runs after Rand.PopState while the note says the preview did not perturb the RNG; whether it draws Rand was not read.
- **wealth-recount-health-type-unread** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchIncidentTools.cs`:576-577: preStateRead needs totalHealth to be int; if 1.6 declares it float, 'before' is null on every call; the type was not read.
- **scene-run-empties-compiled-sample** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSceneTickCore.cs`:186-187: not handled: the SceneRun constructor sets c.Sample = null, so a Compiled reused for a second run has no tracks; JawaBenchHands compiles fresh, the two JawaBenchSceneTick call sites were not traced.

## Pedantic (2, never acted on)

- stale-tool-count-in-header; flight-two-hops-for-end-rows

## Notes outside the rendered document

- RimMandrake mapping (`references/project-appendices.md`): inside RimMandrake both open questions (`tps-explained-open-scope-double-counts`, `deepfire-binds-first-type-copy`) map to polish with the missing evidence named. They are kept here as unverified Problems, action `measure`, because each states its concrete case and one was reproduced on a port.
- Both Problems have their fix outside the reviewed C#. One fix is in a test file of the unit, the other in `Utils/rimbridge_client.py`, which the unit's tools depend on. This review edited nothing (done = report). The only files written are in `/Users/mandrake/ClaudeWork/scratch/bridge-scan/out/cs11/`: `explained_port.py` (the reproduction), `build_findings.py` (the generator of `findings.json`), `findings.json`, `lint.log` and this report.
- Not run: no C# was compiled or run, because this Mac has no dotnet. Every C# claim comes from reading the source, except the TpsExplained one, which was run on a Python port. The port is not the production class.

## Skill friction

- `project-appendices.md` and the main gate disagree on unproved concerns (the main gate says an `unverified` Problem, the RimMandrake rule says polish), and the checker accepts only the main gate's form. A RimMandrake review that follows the project rule cannot carry the concrete case in a field lint knows, so the mapping has to be done by hand after lint.
- "One cause is one finding" sat uneasily with the missing `cancellationToken`: 26 call sites, one cause, and the harm depends on SDK code outside every unit. The skill has no form for "one cause, harm decided by an unread dependency" other than polish marked `could_not_look`, which is what this review used.
