# Code review: RimMandrake Bridge unit cs10 (15 files: JawaBench companion tool files, pure cores, three offline selftest harnesses)

- Level and mode: standard, repo
- Reviewer and date: Claude Opus 5.5 subagent (bridge-scan cs10), 2026-12-12
- Who waits: a live agent driving the game over GABP; each tool body runs on RimWorld's main thread, so its cost is paid by the whole game and by that agent's call timeout (30 s client default)
- Who waits: modcheck Watch sweeps (snapshot.py) reading pawn_census and damage_log once per 600-tick chunk
- Who waits: live proofs (prove_mod_hooks.py, bridge_bundle_proof.py) that turn tool replies into PASS/FAIL rows
- Who waits: offline selftest drivers (selftest_wreck_reads.py, selftest_tps_record.py, the calm-profile driver) that parse the harnesses' U lines
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a wrong or falsely clean answer that a named caller or proof in this repo acts on, traced in source, or a main-thread cost a live driver notices with a measured size; an engine-order claim I could not check stays an open question, and a failure that needs a reload, a timeout or a self-setting mod with no caller shown to produce it is polish (RimMandrake classes every rare failure polish); a shown caller in ordinary operation, or a measured stall, moves a polish line up.
- Polish/pedantic line: Polish has a plausible effect on how a caller reads a reply, on a proof's verdict, or on the next editor of a tool's refusal text; a message's wording, a counter's thread-safety when only one thread writes it, or a return code that no driver reads is pedantic.

**Verdict: 1 Problem to act on, 0 declined Problems for a decision, 1 open question, 9 polish lines (none acted on alone), 3 pedantic.**

## Coverage

- Read: src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSituationalTools.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHandsCore.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchLordJobTools.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsTierCore.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchAnimalStatsTools.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchModHooksCore.cs (whole); src/RimMandrake/bridgetools/CalmProfileSelfTest/Program.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFirstException.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchBillTools.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksJobProbeTools.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchProofHookTools.cs (whole); src/RimMandrake/bridgetools/WreckReadsSelfTest/Program.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPatchSwitchCore.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchLoreStageTools.cs (whole); src/RimMandrake/bridgetools/TpsMathSelfTest/Units.cs (whole); design/specs/2026-11-23-bridge-v2-hands/boundary.md; design/specs/2026-11-23-bridge-v2-mod-hooks/boundary.md; skills/rimbridge-companion/SKILL.md and references/traps.md; callers traced: Utils/modcheck/snapshot.py, detectors.py, watch.py, live_queue/bridge_bundle_proof.py, Utils/rimdrive/session.py, fake.py, selftest.py, bridgetools/prove_mod_hooks.py, TestHooksSelfTest/Program.cs, selftest_wreck_reads.py, JawaBenchTpsTier.cs, JawaBenchModHooks.cs, JawaBenchInit.cs, LoreStages/Source/GameComponent_LoreStage.cs, FlowWorks/Source (designator and designation defs)
- Ran: python3 src/RimMandrake/bridgetools/prove_mod_hooks.py --selfcheck: rc 0, all rows ok including 'a stale sink' (that row feeds a hand-made reply, so it does not exercise the C# counter)
- COULD NOT LOOK: RimWorld 1.6 engine source (Thing.Ingested, Thing.TryAbsorbStack, ThingOwnerUtility.GetAllThingsRecursively); RimSage answers on Archmagi only and no decompiled copy is on this Laptop; a RimSage read of those three methods on Archmagi; the RimBridge SDK's IRimBridgeMainThread.InvokeAsync behaviour on a cancelled token, and whether the host cancels the token when a caller times out; the SDK source is not in this repo; one read of the SDK or one live call that times out while the main thread is held; every C# harness run (CalmProfileSelfTest, WreckReadsSelfTest, TpsMathSelfTest, TestHooksSelfTest, RunUntilSelfTest); no dotnet on this Laptop and the brief bars builds; run the selftest_*.py drivers on Archmagi; main-thread time of jawa/thing_lineage with 200 ids on a full map; no live game; one timed call on a 585-mod save

## Problems

### stale-sink-counter-never-counts

- Reason and action: false-report, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchModHooksCore.cs`:206-233 (`Registry.Arm`)
- Promise: "design/specs/2026-11-23-bridge-v2-mod-hooks/boundary.md, a-mod-that-writes-its-own-sink: "A mod that sets it itself is not stopped; `staleAtArm` counts a sink found set at an arm." The field comment at line 189: "sinks found set at an arm (a run that never ended)"."
- Concrete case: A mod sets RMTrace.Sink itself (or a run's End never called Ended, leaving its sink set). The next run_until arm calls Arm: Leave() nulls that sink at line 231, so line 212 reads null and StaleAtArm stays 0. jawa/mod_hooks list then reports staleAtArm 0, and prove_mod_hooks.py judge_sinks (line 45) passes its 'a stale sink' check on that 0. The counter can never leave 0, so the check cannot fail.
- Evidence: source-trace, read Registry.Arm and Registry.Leave (lines 206-233): Arm calls Leave first, Leave's line 231 nulls every non-null Sink of every mod, then Arm's line 212 tests GetValue(null) != null on a field just set to null; grep found no other writer of StaleAtArm and no selftest unit or plant that sets a sink before an arm
- Why this class and action: The stale case is rare, which RimMandrake would class polish, but the finding is not about the rare case: it is a counter whose increment cannot run, read by a proof as evidence. That is a dead branch feeding a check, which is a Problem in both standards.
- Recurring caller and size: src/RimMandrake/bridgetools/prove_mod_hooks.py judge_sinks, a live proof row that reads staleAtArm == 0 as clean; None
- Smallest fix: In Registry.Arm, count the mods whose Sink reads non-null before calling Leave() (move the line-212 test into a loop ahead of Leave), and add a TestHooksSelfTest unit plus a plant: set a fixture's Sink by hand, Arm, expect staleAtArm 1
- Cost of the change: touches function; revert-commit; regression risk: selftest_test_hooks.py covers Arm and Leave through the fixtures but has no unit that can see the counter; the new unit has to be written and seen red against today's Arm first

```
public int Arm(Action<string, string, string, string> say)
{
    Leave();
    foreach (var m in Mods)
    {
        if (m.Sink == null) continue;
        if (m.Sink.GetValue(null) != null) StaleAtArm++;
...
foreach (var m in Mods) if (m.Sink != null && m.Sink.GetValue(null) != null) m.Sink.SetValue(null, null);
```


## Open questions (a measurement comes before any fix)

- **lineage-fate-misreads-nested-destroy** (wrong-result, unverified) at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSituationalTools.cs`:1268-1274 (`ThingLineage`): The fate rule assumes the destroy event comes after the ingest or absorb event. Postfixes record a destroy nested inside Ingested or TryAbsorbStack first, so a whole meal or merge may read destroyed. Needed: read Thing.Ingested and Thing.TryAbsorbStack in 1.6 through RimSage on Archmagi, or call jawa/thing_lineage live on a meal a pawn has just eaten whole and on a stack just merged whole; if destroy comes first, compare the order-free rule (fate from the kinds present, not from seq order)
  Why this class: Skill: an unverified Problem with its case stated, so the action is measure. RimMandrake's mapping returns an unproved concern as polish; the owner gets it in that form.

## Polish (reported once, not acted on alone)

- **main-thread-hop-without-cancellation-token** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchBillTools.cs` (`BillAdd, BillList, BillRemove (and the hops in SituationalTools, LordJobTools, AnimalStatsTools, FlowWorksJobProbeTools, ProofHookTools, LoreStageTools)`): 16 of the 17 main-thread hops in this unit omit cancellationToken against the skill's 'always pass' rule; bill_*, map_comp_* and lore_stage_* bodies also never check it, so a timed-out write may still run later.
- **damage-log-complete-across-epoch** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSituationalTools.cs`:1149-1175 (`DamageLog`): not handled: after a reload or action=clear resets seq to 0, a sinceSeq from the old epoch filters out every new event yet completeSinceSeq reads true; snapshot.py ignores gameEpoch, and no Watch was found loading a game mid-window.
- **lord-set-job-offers-impossible-route** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchLordJobTools.cs`:412-420 (`LordSetJob`): The refusal says to 'pass args with the parameterless one's own (none)' and the comment says asking for it explicitly is legal, but with no args the guard always refuses, so a parameterless-only intent has no route.
- **bill-list-throw-reads-as-false** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchBillTools.cs`:195-197 (`BillList`): A ShouldDoNow() that throws is reported as shouldDoNow false, the same as 'will not run'; no caller of the field was found.
- **bill-remove-asserts-no-identity** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchBillTools.cs`:253-260 (`BillRemove`): bill_remove deletes by index with no expected recipe (design rule 8), so an index read before another bill was added or removed deletes the wrong bill; Stillsand calls it with billIndex 0.
- **bill-add-legacy-second-decider** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchBillTools.cs`:41-156 (`BillAdd`): jawa/bill_add_legacy has no code caller in ~/dev (only prose, tool_census and tool_schemas.json) and duplicates jawa/bill_add; deletion is owed a check of the northstar driver's schema use.
- **thing-lineage-walk-cost-unmeasured** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSituationalTools.cs`:1194-1212 (`FindThingAnywhere`): Each of up to 200 ids walks every map's things, a recursive holder walk and the world on the main thread; no recurring caller found and no timing exists.
- **lore-stage-fail-shape-not-described** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchLoreStageTools.cs`:75-115 (`LoreStageSet`): The Description says it fails 'loudly (present=false)', but Fail returns {success, message, details} with no present key; no caller found.
- **census-truncated-overcounts-on-errors** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSituationalTools.cs`:734-818 (`PawnCensus, PawnRoles`): truncated = pawns.Count - limit, but rows that threw do not fill the limit, so the count of unread pawns is too high; snapshot.py uses it only as a boolean.

## Pedantic (3, never acted on)

- empty-lord-range-message; cap-note-not-interlocked; wreck-harness-exit-always-zero

## Summary

- Counts: 1 Problem (verified, fix), 1 open question (unverified Problem, measure), 9 polish, 3 pedantic, 0 next version, 0 rejected.
- Top Problem: `stale-sink-counter-never-counts`. `Registry.Arm` calls `Leave()`, which nulls every sink, and only then checks for a stale sink. So `staleAtArm` is always 0, and `prove_mod_hooks.py judge_sinks` passes its stale-sink check every time.
- Token lens: not applicable; nothing in this unit calls a model.

## Skill friction

- The RimMandrake appendix returns an unproved concern as polish, but the skill's lint requires an unverified Problem with a stated case to be `problem`/`measure`. I followed the skill's form and put the RimMandrake mapping in `class_reason`. The owner's six-field object would carry `lineage-fate-misreads-nested-destroy` as polish.
- Telling "rare failure" apart from "a counter that cannot count" took a judgment call. RimMandrake classes every rare failure as polish, but the stale-sink finding is a dead branch feeding a proof, not a rare failure. Neither text names this case.

Files: `findings.json` (linted PASS, `lint.txt`), generator `gen/make_findings.py`, selfcheck log `pmh.log`. No `outcomes.jsonl` yet: nothing is settled.
