# Code review: unit cs13: bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksPlaytest.cs, JawaBenchCondProbes.cs, JawaBenchSafetyCore.cs, JawaBenchSwcpCharacterTools.cs, JawaBenchArgGuard.cs, JawaBenchTransporterLaunchTools.cs, JawaBenchHostileTools.cs, JawaBenchStageReadBack.cs, JawaBenchReceiptCore.cs; RunUntilSelfTest/Program.cs; TpsMathSelfTest/UnitsTier.cs, UnitsStallDump.cs; AwarenessSelfTest/UnitsSafety.cs, Program.cs; TestHooksSelfTest/Fixtures/Fixtures.cs (RimMandrake)

- Level and mode: standard, repo
- Reviewer and date: claude-opus-5.5 (bridge-scan subagent), 2026-12-12
- Who waits: agents driving a live RimWorld through rimbridge_client: every tool body here except jawa/bridge_arg_report runs inside ctx.MainThread.InvokeAsync, so the game frame waits for it
- Who waits: the FlowWorks playtest driver: PlaytestFrame runs inside Unity Update, up to frameBudgetMs (5-500 ms) of ticking per frame, plus whatever untimed scenario setup runs between yields
- Who waits: FlowWorks/northstar/playtest_runner.py: polls jawa/playtest_status, then re-derives the verdict from the journal and prints a disagreement with jawa/playtest_collect
- Who waits: the CAMPAIGN profile gate (JawaBenchCompanionSafety.Check, a Harmony prefix on every jawa tool): calls JawaBenchSafetyCore.Allowed on every tool call
- Who waits: the RimBridgeServer argument binder: JawaBenchArgGuard.Prefix runs on every tool call on the bridge, from every provider
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a stated promise broken in ordinary operation with a named caller that acts on it (an agent driving the bridge, playtest_runner.py, the CAMPAIGN gate that guards canonical saves), a stated promise that a named broken implementation would get past every test, or code proved dead by a complete repo search; following RimMandrake's appendix, a rare failure or an unproved case is polish naming its missing evidence, and a main-thread cost stays polish until a recurring caller and a measured size exist. A finding moves up when a call site, a recorded run or a measured frame stall shows the input or the cost.
- Polish/pedantic line: Polish plausibly changes what a caller reads from a tool reply, the game state a tool leaves behind, or what the next editor believes about the code; a choice with no effect on any reply, game state or reader (a helper's name, an awkward await, a silent odd-arity guard on a private builder every call site uses evenly) is pedantic.

**Verdict: 3 Problems to act on, 0 declined Problems for a decision, 0 open questions, 19 polish lines (none acted on alone), 3 pedantic.**

## Coverage

- Read: all 15 files of the unit, whole (5,385 lines); callers and callees traced outside the unit: JawaBenchCompanionSafety.cs (Check, CheckReserved, Effective, install), JawaBenchTpsSampler.cs (JawaBenchTpsTools constructor), JawaBenchInit.cs (guard install), JawaBenchCacheTools.cs (tile cache fields), JawaBenchCondCore.cs (FValues, path refusal), JawaBenchPathCore.cs header, FlowWorks/northstar/playtest_runner.py (verdict, run_once), Utils/load_policy.json, bridgetools/selftest_review_tools.py, bridgetools/selftest_cond_probes.py; promise sources: skills/rimbridge-companion/SKILL.md, skills/rimbridge-companion/references/traps.md, design/RimMandrake/bridge_conditions_2026-11-06/build_spec.md (thing.field rows), design/specs/2026-11-23-canonical-save-guard/boundary.md (grep), src/RimMandrake/rimflow/roles/code_review.md (Problem reasons, rare-failure rule); reference searches: git grep over the whole RimMandrake checkout (C#, Python, Markdown, JSON) for ExpiresUtc, GameEpochs.Last, colonistsSeenWithJob, QuietBlock.On/UntilS, StageReadBack.Count, HasSettingsType, PWait.satisfied, SafetyCore.Allowed callers and per-operation gate tests
- Ran: python3 src/RimMandrake/bridgetools/selftest_cond_probes.py: exit 0, 'cond probes selftest: all checks passed'; cd src/RimMandrake/bridgetools && python3 -m unittest selftest_review_tools: exit 0, 'Ran 8 tests ... OK'
- COULD NOT LOOK: the C# self-test harnesses of this unit (AwarenessSelfTest, RunUntilSelfTest, TpsMathSelfTest, TestHooksSelfTest); dotnet is not installed on this Mac; a run on Archmagi with dotnet would settle pass or fail. Nothing here claims any of them passes; RimBridgeServer.AnnotatedExtensionCapabilityProvider.BindArguments and NormalizeInvocationArguments: the third-party DLL and a decompile of it are not in reach of this machine; a decompile would settle the binder's key comparer; RimWorld 1.6 source for CompLaunchable.CanLaunch on an ungrouped pod and GenSpawn WipeMode.Vanish for a building over items: the decompiled tree lives on Archmagi only (research/RimMandrake/reference/rimworld_decompiled_source.md); RimSage or that tree would settle it; any live-game measurement (frame time of the playtest fixture search, memory held by FwCache, full-recipe run wall time): read-only review on a Mac with no game; a live run on ArchSmall would settle each

## Problems

### campaign-per-operation-gate-untested

- Reason and action: promise-untested, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSafetyCore.cs`:159-166 (`JawaBenchSafetyCore.Allowed`)
- Promise: "SafetyCore header, THE PROFILE LAW: 'CAMPAIGN ... switches OFF arbitrary invocation / debug actions, test-only tools ... The unit test fails when a must-stay-available authoring tool is denied or a must-be-off tool is allowed.' CampaignDenied files jawa/job_trace, jawa/alloc_probe, jawa/log_autoopen_suppress and jawa/mod_settings_fields as FTestOnly, and Allowed lets each through in CAMPAIGN except one operation."
- Concrete case: Broken implementation that passes every test: change 'case "jawa/job_trace": return operation != "arm";' to 'return true;' (or the alloc_probe, log_autoopen_suppress or mod_settings_fields line likewise). UnitsSafety calls Allowed only with no action and only for the MustBeOff and MustStay lists, none of which names these four tools; campaign_denies_a_small_set counts the same with or without the change, because an empty operation is already allowed; selftest_review_tools pins only the rand_trace line. CAMPAIGN then arms job_trace, runs alloc_probe calibrate, raises log_autoopen_suppress testerror's real red error, or writes a mod setting through mod_settings_fields on a canonical save, and no test goes red.
- Evidence: source-trace, read Allowed (SafetyCore 154-168) and every check in AwarenessSelfTest/UnitsSafety.cs 83-97; searched the repo for any other caller of SafetyCore.Allowed (only JawaBenchCompanionSafety.Check and UnitsSafety) and for any test naming job_trace arm, alloc_probe calibrate, log_autoopen_suppress testerror or mod_settings_fields set under CAMPAIGN (none); selftest_review_tools.py 23-29 pins only the rand_trace case line
- Why this class and action: RimMandrake reason 2 (a promise could be broken and no test would go red), with the broken component named; the test file is the safety core's own test file, so the fix stays in one file.
- Smallest fix: Add one check per case to SafetyUnits.Run in UnitsSafety.cs: Allowed(tool, Campaign, deniedOp) is false and Allowed(tool, Campaign, allowedOp) is true for rand_trace (arm vs read), job_trace (arm vs read), mod_settings_fields (set vs read), alloc_probe (calibrate vs read), log_autoopen_suppress (testerror vs get); see each go red on the 'return true' mutant, then green on the real code.
- Cost of the change: touches file; revert-commit; regression risk: Test-only change in the safety core's own test file; it compiles against the production SafetyCore already staged into AwarenessSelfTest.

```
case "jawa/rand_trace": return operation == "" || operation == "read" || operation == "off";
case "jawa/job_trace": return operation != "arm";
case "jawa/mod_settings_fields": return operation == "read";
case "jawa/alloc_probe": return operation != "calibrate";
case "jawa/log_autoopen_suppress": return operation != "testerror";
...
var on = S.MustBeOffInCampaign.Where(t => S.Allowed(t, S.Campaign)).ToList();
check(on.Count == 0, "debug_test_tools_refused_in_campaign", string.Join(",", on));
```

### safety-core-dead-members

- Reason and action: dead, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSafetyCore.cs`:189-212, 309 (`ProfileFile.ExpiresUtc, GameEpochs.Last`)
- Concrete case: Complete reference search of the checkout: ExpiresUtc is written once and read nowhere (the header itself says '"expiresUtc" ends nothing'); GameEpochs.Last has no reader in code, tests or Python. A reader of Effective sees a parsed expiry and looks for where it is honoured; there is no such place.
- Evidence: source-trace, git grep -n -w ExpiresUtc over the whole RimMandrake checkout: two hits, the declaration (189) and the assignment (211); ProfileFile instances live only in the local `f` of JawaBenchCompanionSafety.Effective (line 126) and are never stored or serialized. git grep for '.Last' that is not a call (C#, Python) and for 'Epochs.Last': no reader of GameEpochs.Last anywhere; the one GameEpochs instance (CompanionSafety 64) is read only through For(). Neither is a [Tool], a Harmony target or a config-loaded name.
- Smallest fix: Delete the ExpiresUtc field and the assignment, keeping the TryParse as a validity check (an unparseable expiresUtc still reads CAMPAIGN, as UnitsSafety expects nothing either way); delete GameEpochs.Last.
- Cost of the change: touches file; revert-commit; regression risk: UnitsSafety uses neither member; the AwarenessSelfTest and LiveToolsSelfTest builds that compile this file would show any missed reader as a compile error.

```
internal DateTime? ExpiresUtc;
...
if (p.Value is string s && DateTime.TryParse(s, CultureInfo.InvariantCulture,
        DateTimeStyles.AdjustToUniversal | DateTimeStyles.AssumeUniversal, out var t)) f.ExpiresUtc = t;
...
internal int Last { get { lock (_gate) return _epoch; } }
```

### jobwatch-dead-counter

- Reason and action: dead, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksPlaytest.cs`:959-973 (`JobWatch.colonistsSeenWithJob`)
- Concrete case: Complete reference search: the field is incremented and never read or written to the journal; by construction it never exceeds 1, so its name (a count of colonists seen with the job) also misstates what it could hold.
- Evidence: source-trace, git grep -n colonistsSeenWithJob over the whole checkout: two hits, both in this file (declaration 959, increment 969); JobWatch.ToDict (973) does not emit it and PJson serializes only dictionaries, so no journal line carries it. Look() returns right after the increment and returns early once taker is set, so the counter can only ever be 0 or 1.
- Smallest fix: Delete the field and its increment.
- Cost of the change: touches lines; revert-commit; regression risk: No test reads JobWatch; the companion build shows any missed reader as a compile error.

```
public string taker; public int tick = -1; public bool playerForced; public bool drafted; public int colonistsSeenWithJob;
...
colonistsSeenWithJob++;
return;
...
public Dictionary<string, object> ToDict() => PD("taker", taker, "tickTaken", tick, "playerForced", playerForced, "takerDrafted", drafted);
```


## Polish (reported once, not acted on alone)

- **invoke-async-without-cancellation-token** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksPlaytest.cs`:93-134: playtest_start/status/collect, cond_eval, swcp_character_roster/spawn and transporter_launch call MainThread.InvokeAsync without cancellationToken, against traps.md section 3 'always pass cancellationToken to InvokeAsync'.
- **playtest-verdict-twin-diverges** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksPlaytest.cs`:236-252 (`PlaytestVerdict`): The docstring says playtest_runner.py's verdict() is the same rule, but only the Python twin checks scenariosPlanned against the scenario count; no ordinary run differs (Finish runs after every scene) and the runner prints any disagreement. (classed: duplicate decider with no reachable differing input found)
- **playtest-wall-limit-names-no-danger** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksPlaytest.cs`:436, 499 (`PlayRun.MaxRunWallSec`): The 1200 s in-game abort names no danger, restates a number outside load_policy.json (whose note says never to), and differs from the GSS runner's 1500 s; whether a full recipe fits is unmeasured.
- **playtest-run-id-second-collision** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksPlaytest.cs`:442-445 (`PlayRun..ctor`): not handled: two playtest_start calls in one UTC second with one seed get one run id and one journal, so the second run appends after the first run's run_end and pRuns loses the first run.
- **playtest-fixture-search-outside-frame-budget** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksPlaytest.cs`:738-762, 395-400 (`PFindRect, PCtx.Call`): PFindRect sorts every map origin and checks each rect cell with a reflective GetMethod+Invoke per cell, all between two yields, so one frame can run far past frameBudgetMs; the frame time is unmeasured.
- **cond-fwcache-holds-unloaded-game** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCondProbes.cs`:265-291 (`VerseProbeSource.FwCache`): The static FwCache keeps each map's excavation MapComponent (and through it the Map and the old Game) after a load or a return to the menu, until the same uniqueID is read again; the memory held is unmeasured.
- **thing-field-and-value-probe-disagree-on-getters** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCondProbes.cs`:489-529 (`CompilePath`): thing.field calls any property getter on its path, while the value probe (JawaBenchPathCore) refuses an unreviewed getter as PATH_CALLS_METHOD; no getter with a side effect is named on a path a caller uses. (classed: two deciders of 'may this path be read', no harmful input shown)
- **lenient-survives-into-campaign** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchArgGuard.cs`:337-341 (`BridgeArgReport`): not handled: 'lenient' set under TEST leaves OwnStrict false after a load into CAMPAIGN, although the refusal says lenient 'is off under the CAMPAIGN profile'; no caller in the repo sends lenient.
- **arg-guard-key-case-may-hide-a-drop** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchArgGuard.cs`:202-207 (`JawaBenchArgGuard.Prefix`): The guard treats a key as declared under OrdinalIgnoreCase; if the binder's TryGetValue is case-sensitive, a wrong-case key (DryRun for dryRun) passes the guard and is still dropped, so a dry run would mutate.
- **arg-guard-first-call-caveat-stale** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchArgGuard.cs`:52-55, 387-388: firstCallCaveat and header item 2 say the first call is bound before the patch, but the JawaBenchTpsTools constructor installs the guard at bridge registration (Player.log shows it before the profile gate line); no code reads the caveat.
- **arg-guard-warning-says-dropped-when-refused** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchArgGuard.cs`:234-237: For this companion's own tools under OwnStrict the log line says the bridge 'DROPPED them silently' just before the same call is refused, so a log reader sees a drop that did not run.
- **arg-report-unknown-action-omits-own** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchArgGuard.cs`:358-359: The unknown-action refusal lists report, clear, strict and lenient but not 'own', the only action that restores the default.
- **swcp-private-field-rename-reads-never-drawn** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSwcpCharacterTools.cs`:144-148, 349-359: not handled: if SWCP renames the private `characters` field, the roster reports tracked=false for every character with trackerAvailable=true, and spawn reports wasNewlyGenerated=true for a reused pawn.
- **transporter-dry-run-skips-gates-on-spawn-path** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTransporterLaunchTools.cs`:63-65, 140-158: The Description says the default dry run 'reports every gate without launching', but the default spawn path returns only the cell verdict with no canLaunch, distance or range; no repo caller relies on it.
- **transporter-refusal-leaves-loading-group** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTransporterLaunchTools.cs`:179-213: On an existing ungrouped pod with dryRun=false, InitiateLoading forms a group before the roof and CanLaunch refusals, and the refusal neither undoes nor reports that group.
- **transporter-dry-run-ungrouped-canlaunch-unknown** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTransporterLaunchTools.cs`:188, 229-252: A dry run on an existing ungrouped pod reads CanLaunch with no group, which the real call would form first, so its canLaunch may predict a refusal (or throw) that the real launch would not meet.
- **kill-hostiles-destructive-default** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHostileTools.cs`:40: jawa/kill_hostiles defaults dryRun=false against companion design rule 4 (destructive defaults to off); scripts call it with no arguments to sweep, so changing the default would break them. (classed: a design rule, not a tool promise; callers depend on the default)
- **tile-cache-verify-skips-one-field** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHostileTools.cs`:157-158 (`WorldTileCacheReset`): verifiedNull reads back four of the five nulled fields (not tmpSecondaryBiome) while the ResultDescription says every targeted cache reads null.
- **handshake-schema-comment-stale** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSafetyCore.cs`:383 (`HandshakeSchema`): The comment 'not yet deployed anywhere: still /1' is false (Transient handshake captures from 2026-10-10 carry companion_handshake/1), and it is the reason given for not bumping the schema.

## Pedantic (3, never acted on)

- accesstools2-name; await-task-fromresult; pd-odd-arity-silent
