# Code review: Bridge unit cs12: 16 files under /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools (JawaBenchCondCore, SystemTools, FlowWorksTools, CompanionSafety, FactionTerritoryTools, StallDump, TpsProfiler, LogAutoOpenSuppress, TpsStages, TpsLifecycle, HeatEventTools, and the selftests UnitsCalmLifecycle, SceneTickSelfTest/Program, ForceSelfTest/Program, UnitsQuietPhase, UnitsInstall)

- Level and mode: standard, repo
- Reviewer and date: claude opus 5.5 (bridge-scan unit agent), 2026-12-12
- Who waits: the game's main thread: every [Tool] body inside ctx.MainThread.InvokeAsync, the TPS stage hooks (10 per tick) and a stepped cond run (once per tick); budget build_spec 1.6: 0.2 ms per tick for evaluation
- Who waits: an agent or harness blocked on a bridge call: seconds; the stall watchdog dumps after 60 s
- Who waits: the profile gate prefix on every jawa tool call: well under a millisecond (cached profile, file re-read every 2 s)
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a wrong or false answer an agent or harness acts on in ordinary bridge use, a stated promise whose test passes a named broken implementation, provably dead code, or a main-thread cost on a per-tick or per-call path with a counted or measured size; following RimMandrake's appendix, a rare failure and an unproved concern are polish, and a measured per-tick cost or a real caller of the input would move one across.
- Polish/pedantic line: Polish has a plausible effect on a later run, an agent reading a result, or the next editor (a constant twin that can drift, an unmeasured per-tick allocation, a self-label the gate does not honour); a wording or exit-code choice whose only reader already handles it is pedantic.

**Verdict: 5 Problems to act on, 0 declined Problems for a decision, 0 open questions, 10 polish lines (none acted on alone), 2 pedantic.**

## Coverage

- Read: all 16 unit files, whole (5,992 lines); callers and callees to trace claims: JawaBenchSceneTickCore.cs 170-260, JawaBenchCondProbes.cs (binding, Box cache, cond_eval), JawaBenchSafetyCore.cs 95-170 and 233-286, JawaBenchTpsSampler.cs 440-470 and 600-627, JawaBenchForce.cs 290-300, JawaBenchHands.cs 645-660, selftest_scene_force.py, RM_MapComponent_Excavation.cs public signatures, RM_Volume.cs and RM_LevelSolve.cs unit constants, BeskarArmorer State.cs, design/specs/2026-11-23-bridge-v2/boundary.md (DOES NOT SURVIVE, giver-order promises), design/specs/2026-11-23-canonical-save-guard/boundary.md, build_spec.md 1.5-1.6, skills/rimbridge-companion/SKILL.md (grep for promises)
- Ran: python3 -I src/RimMandrake/Utils/northstar_driver/lint_calls.py src/RimMandrake/GimmeSomeSlack/northstar/scene_rows.py (read-only lint): rc 1, MISSING_REQUIRED deepenLevels at lines 707 and 708; python3 -I json.loads on a spaced \u escape: the Python twin refuses it; reference searches (grep) over the whole RimMandrake checkout for LockRefusals, JawaBenchTpsProfiler.MainThreadId, JawaBenchTpsStages.Count, JawaBenchStallDump.Write(double,int)
- COULD NOT LOOK: every C# selftest result (CondSelfTest, SceneTickSelfTest, ForceSelfTest, TpsMathSelfTest, LiveToolsSelfTest); done=report forbids builds and they need the Windows dotnet stage; run each harness's python runner; RimBridgeServer's own argument binder for a missing parameter with no default; its source is not vendored (bridge_system.md P42); a live call of jawa/flowworks_excavation_drive without deepenLevels; FactionTerritories settings clamp and rounding; vendor/mod_sources holds only SOURCES.md, the decompiled source the file cites is absent; read the mod's ExposeData; per-tick cost of a rect probe in a stepped run; no live run; AllocProbe or evalMsMax on a run with a 32x32 rect

## Problems

### target-comparison-test-cannot-fail

- Reason and action: promise-untested, **fix**
- Where: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/ForceSelfTest/Program.cs`:120-126 (`ASuccessfulThinkOrderReportsTheTargetComparison`)
- Promise: "selftest_scene_force.py docstring check 5: "a successful think-tree order reports the giver's target comparison""
- Concrete case: Change JawaBenchForce.cs:299 to `Reason = JobText(res.Job)` (drop `+ onTarget`): the fake host still hands the core a reason containing the comparison, the core passes it through, and check 5 stays ok; jawa/ordered_job then reports a JobGiver job on another target with no 'not the asked' text, and an agent reads the order as aimed where it asked.
- Evidence: source-trace, read ForceSelfTest/Program.cs 120-126, its runner selftest_scene_force.py 47-60 and 148-149 (compiles JawaBenchForceCore.cs plus only StartGiven of JawaBenchForce.cs; check 5 has no wired() call and no plant), and JawaBenchForce.cs 298-299 where the comparison text is built
- Why this class and action: The promise's reader (an agent calling jawa/ordered_job) is outside the unit, so this is promise-untested under the ruling on out-of-scope readers; the fix lands in the harness runner, the test's own file pair.
- Smallest fix: add to t_a_successful_think_order_reports_the_target_comparison a wired("JawaBenchForce.cs", "res.Job.targetA == t", "JobText(res.Job) + onTarget") call, combined with both(), as checks 1-4 do
- Cost of the change: touches file; revert-commit; regression risk: selftest_scene_force.py only; wired() blanks string literals, so the needles must be code, as given; see it red by deleting `+ onTarget` in a copy

```
var h = new FakeHost { GivenReason = "RM_RaiderFetchFallen#41; on other, not the asked fallen" };
var r = K.Order(Rescue("giver"), h, new K.ForceLog(), "s1");
...
Need((G(r, "reason") as string) == h.GivenReason, "missing comparison with the requested target"));
...
def t_a_successful_think_order_reports_the_target_comparison():
    return unit("a_successful_think_order_reports_the_target_comparison")
...
string onTarget = t.IsValid ? (res.Job.targetA == t ? "; on the asked target" : "; on " + res.Job.targetA + ", not the asked " + t) : "";
return new GiverAnswer { Given = true, Via = ty.Name, Node = where, Job = res, Reason = JobText(res.Job) + onTarget };
```

### lock-refusals-counter-never-read

- Reason and action: dead, **fix**
- Where: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCompanionSafety.cs`:54, 254 (`JawaBenchCompanionSafety.LockRefusals`)
- Concrete case: Search scope: all files in /Users/mandrake/dev/RimMandrake (C#, Python, design, skills, JSON). Run-lock refusals are counted and no handshake, tool or log ever shows the count, so a reader believes lock refusals are reported somewhere.
- Evidence: source-count, grep -rn LockRefusals over the whole RimMandrake checkout, every file type: 2 hits, both in JawaBenchCompanionSafety.cs (declaration, increment); no reflection-by-name read; the handshake gate block (lines 420-427) reports refusals and gateErrors but not this
- Smallest fix: either delete the field and the increment, or report it as gate.lockRefusals in the handshake gate block beside refusals (one line); the owner picks which
- Cost of the change: touches lines; revert-commit; regression risk: no test reads it; adding it to the handshake is additive to companion_handshake/1

```
internal static long LockRefusals;
...
if (no != null) Interlocked.Increment(ref LockRefusals);
```

### stall-dump-write-overload-uncalled

- Reason and action: dead, **fix**
- Where: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStallDump.cs`:113 (`JawaBenchStallDump.Write(double, int)`)
- Concrete case: Search scope: /Users/mandrake/dev/RimMandrake/src, C# and Python; the class is internal and no InternalsVisibleTo names another assembly for JawaBench.BridgeTools. Zero callers.
- Evidence: source-count, grep over src/ (.cs, .py) for JawaBenchStallDump.Write, SD.Write and bare Write( in the StallDump selftests and the watchdog: 0 callers of the two-argument overload; Tick and Warm call the four-argument form
- Smallest fix: delete line 113
- Cost of the change: touches lines; revert-commit; regression risk: compile-only; TpsMathSelfTest and LiveToolsSelfTest compile this file and call neither overload by two arguments

```
internal static string Write(double quiet, int episodeDump) => Write(quiet, episodeDump, Dir(), false);
```

### tps-stages-count-uncalled

- Reason and action: dead, **fix**
- Where: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsStages.cs`:40 (`JawaBenchTpsStages.Count(int)`)
- Concrete case: Search scope: /Users/mandrake/dev/RimMandrake/src, C#. Zero callers in the companion or any harness.
- Evidence: source-count, grep over src/ .cs for .Count(S.C..., Stages.Count(, st.Count( and similar: no caller; Total(int), its sibling, is used by UnitsLifecycle.cs and UnitsStages.cs
- Smallest fix: delete line 40
- Cost of the change: touches lines; revert-commit; regression risk: compile-only

```
internal long Count(int c) => _count[c];
```

### profiler-main-thread-id-write-only

- Reason and action: dead, **return**
- Where: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsProfiler.cs`:136 (`JawaBenchTpsProfiler.MainThreadId`)
- Concrete case: Search scope: whole RimMandrake checkout. A reader of the profiler sees a captured main thread id and assumes the hooks compare against it; they do not.
- Evidence: source-count, grep for MainThreadId over the checkout: JawaBenchTpsProfiler.MainThreadId is declared (profiler 136) and assigned once (TpsSampler.cs:447) and never read; the profiler's hooks decide the thread with OnMain() (UnityData.IsInMainThread)
- Why this class and action: Two files, so the fix is a return to the owner rather than a one-file fix; kept a Problem by the dead-code ruling.
- Smallest fix: delete the field and the assignment at JawaBenchTpsSampler.cs:447
- Cost of the change: touches several-files; revert-commit; regression risk: selftest_bridge_hooks.py's THREAD regex counts the token MainThreadId as a thread check; confirm the sampler hook at line 447 still matches through OnMain() before deleting

```
internal static int MainThreadId = -1;
...
if (JawaBenchTpsProfiler.MainThreadId < 0) JawaBenchTpsProfiler.MainThreadId = Thread.CurrentThread.ManagedThreadId;
```


## Polish (reported once, not acted on alone)

- **rect-probe-builds-unused-cell-keys** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCondCore.cs`:408-415, 983-995 (`Evaluator.ReadProbe`): A rect read builds a List and one CellKey string per cell per tick (up to 1,024) that the live source ignores; cost unmeasured and no live caller uses a rect. (classed: boundary.md DOES NOT SURVIVE covers 'a condition over a rectangle allocates its cells'; the unused key string is the part not covered.)
- **unicode-escape-accepts-spaces** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCondCore.cs`:236-240 (`PString`): NumberStyles.HexNumber allows leading and trailing white space, so C# reads "\u 041" as A where the Python twin refuses it (ran): the byte-identical twins diverge on input nothing sends.
- **deep-json-nesting-overflows-stack** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCondCore.cs`:138-178 (`PValue`): not handled: the recursive parser has no depth cap before MaxNodes is checked, so a tree string nested tens of thousands deep would overflow the main thread's stack and end the game process; no caller sends one.
- **watch-event-built-past-cap** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCondCore.cs`:1316-1330 (`CondRun.EvalWatch`): Each watcher hit builds its event and Records() before the MaxEvents check, so past the cap every hit still allocates on the main thread and is thrown away; no caller measured near the cap.
- **drive-deepen-levels-has-no-default** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksTools.cs`:486-487 (`FlowWorksExcavationDrive`): deepenLevels is required though 0 means 'leave depth alone', and under_liquid_pit (scene_rows.py:707-708) omits it (lint MISSING_REQUIRED, ran); what RimBridgeServer's binder does then is unknown. (classed: The concrete harm depends on an out-of-scope binder; RimMandrake returns an unproved concern as polish.)
- **water-metre-factor-hard-coded** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksTools.cs`:451, 540: waterM is computed as waterDl * 0.5 / 10000 in two tools (and in JawaBenchCondProbes), a twin of FlowWorks' MetresPerUnit that would go silently wrong if the unit changes; reading the constant by reflection would track it.
- **spawn-flood-test-only-not-gated** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksTools.cs`:162-183 (`FlowWorksSpawnFlood`): The tool calls itself TEST-ONLY but is not in the gate's test-only family, so it runs on a canonical campaign save; either the family or the label is wrong.
- **territory-road-rounding-not-refused** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFactionTerritoryTools.cs`:142, 225-246: The parameter says roadMovementDifficultyPercent is rounded to a multiple of 5 by the mod's clamp, but only the range is refused, so if that rounding runs on load a value of 123 reads back as 123 and the game keeps 125.
- **tiny-autosave-interval-not-refused** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSystemTools.cs`:769-773 (`PrefsTool`): not handled: the refusal stops 0 and below, but a positive interval under half a tick also rounds AutosaveIntervalTicks to 0 (the danger the tool names); callers pass 14.0.
- **hard-max-ticks-twin-constant** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCondCore.cs`:54: HardMaxTicks repeats JawaBenchVitalsCore.HardAdvanceCap by comment only; no test pins them equal, so a change to one leaves the cond compiler accepting a limit vitals refuses.

## Pedantic (2, never acted on)

- log-suppress-param-omits-testerror; force-harness-exits-zero-on-fail

## Rejected claims

- **canal-dig-stub-is-dead** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksTools.cs`:53-79 (`CanalDig`): Deliberate loud stub on record (owner ruling 24, 2026-09-16, stated in the file header and the tool description): kept so a caller gets the reason instead of 'no such tool'.

## Skill friction

- The skill keeps an unproved claim with a concrete case as an `unverified` Problem to `measure`; RimMandrake's appendix returns it as polish. Inside RimMandrake I followed the appendix, so `drive-deepen-levels-has-no-default` (a real caller omits a required argument, lint-confirmed, binder unknown) is polish with `could_not_look`. A reader of the verdict line sees "0 open questions" where the generic skill would show one.
- `target-comparison-test-cannot-fail` is located at the test (`ForceSelfTest/Program.cs`) but its smallest fix lands in the runner (`selftest_scene_force.py`). Lint accepts `blast_radius: file` on the strength of the "test file counts as part of that one file" rule; the two-file harness pair stretches that rule.
