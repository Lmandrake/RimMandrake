# Code review: Bridge unit cs04: 14 files of src/RimMandrake/bridgetools (JawaBench.BridgeTools pawn, TPS writer, force, world taps, cast core, debug-action menu, batch reads, tick timing, load-stall probe, inhabited, droidworks, draw order, set_forbidden; BridgeProbeSelfTest/Program.cs)

- Level and mode: standard, repo
- Reviewer and date: Claude Opus 5.5 subagent (bridge-scan cs04), 2026-12-12
- Who waits: an agent driving a live game through a [Tool] call; every tool except jawa/load_stall_probe runs inside one main-thread hop, so the game's frame waits for the whole lambda
- Who waits: scene and validation scripts (Python) that read success, readBack and counts off the replies and act on them
- Who waits: the TPS writer thread and the game's quit path (shutdown drain 2 s, archive 3 s)
- Who waits: the selftest suite (run_selftests.py) and its nightly, which runs selftest_tool_metadata_stale.py
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a wrong or silent state a caller in this repo acts on, a promise on a boundary page, skill page or tool Description broken for an input ordinary scene or test operation produces, a test the suite runs that is red for a reason outside the code it checks, or provably dead code; following RimMandrake's own rule, a rare failure or a concern with no recorded case (unknown SDK behaviour, no live run) is polish naming the missing evidence, and a cost needs a measured per-call or per-tick size.
- Polish/pedantic line: Polish has a plausible effect on how a caller reads a reply, on a later scene run on the same save, or on how the next editor reads a stated rule; indentation, a needless async/Task.FromResult, or a cast style with no effect on any reply or reader is pedantic.

**Verdict: 3 Problems to act on, 0 declined Problems for a decision, 0 open questions, 13 polish lines (none acted on alone), 3 pedantic.**

## Coverage

- Read: src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPawnTools.cs (all 2128 lines); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsWriter.cs; src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchForce.cs; src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorld.cs; src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCastCore.cs; src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDebugActionMenuTool.cs; src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchBatchReadTools.cs; src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchThingTickTiming.cs; src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchLoadStallProbe.cs; src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchInhabitedTools.cs; src/RimMandrake/bridgetools/BridgeProbeSelfTest/Program.cs; src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDroidworksTools.cs; src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDrawOrderCore.cs; src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSetForbiddenTool.cs; promise sources: skills/rimbridge-companion/SKILL.md and references/traps.md, history.md; design/specs/2026-11-23-bridge-v2/boundary.md (STAGE READ-BACK, COLONY STATION HOLDS); callees and callers traced outside the unit (excerpts): JawaBenchTpsMath.PlanRetention, JawaBenchTpsSampler install/OnQuit, JawaBenchForceCore.Order/SetMotive, JawaBenchStageReadBack, JawaBenchSafetyCore families, JawaBenchSceneTickCore ISceneCast, Utils/colony_holds.py, Utils/tps_record.py plan_retention, selftest_tool_metadata.py, selftest_tool_metadata_stale.py, callers of pawn_mental/pawn_traits/pawn_gear/pawn_get
- Ran: python3 src/RimMandrake/bridgetools/selftest_review_tools.py -> rc 0, 8 tests OK; python3 src/RimMandrake/bridgetools/selftest_prove_load_stall_probe.py -> rc 0, ALL PASS; python3 src/RimMandrake/bridgetools/selftest_tool_metadata_stale.py -> rc 1, FAIL unexpected preprocessor symbol in JawaBenchInit.cs; selftest_tool_metadata.gm_gated_names_from_source over a scratch folder holding only a copy of JawaBenchLoadStallProbe.cs -> rc 1, FAIL unexpected preprocessor symbol #if JAWA_RW17; reference searches (grep) across the RimMandrake repo for Cast.Reconciled, InvokeAsync token use, readers of set_forbidden, pawn_mental start, pawn_get hediffs
- COULD NOT LOOK: what RimBridgeServer's MainThread.InvokeAsync does with a cancellation token while the work is queued; the SDK ships without source; needs a live call cancelled while the main thread is held, with and without the token; every claim about live game behaviour (engine methods' silent refusals, Hediff count of real pawns, StartJob's use of the thinkTree argument); no game was driven, by the brief; needs a live run or a RimSage read; the offline C# selftest harnesses (CastTracksSelfTest, WorldTapsSelfTest, StageOpsSelfTest, TpsMathSelfTest, BridgeProbeSelfTest); they need a dotnet build, which the brief forbids; needs their runs on Archmagi; whether orphan .archiving_*.tmp files exist in the TPS log archive on the Windows boxes; the record dirs are on Archmagi and SteveDesktop; needs a directory listing there

## Problems

### set-forbidden-release-allows-what-was-forbidden

- Reason and action: promise-not-kept, **return**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSetForbiddenTool.cs`:46-54 (`SetForbidden`)
- Promise: "boundary.md, THE COLONY STATION HOLDS: "`s.close` gives each pawn its own area and the things their own state back." (colony_holds.release docstring: "the station's things back their own state")"
- Concrete case: a colony stage whose station rect holds a stack the colony already had forbidden (raid loot is forbidden on drop): take() forbids it again (counted in `changed`), release() sets forbidden=False on the whole rect, so after s.close the stack is allowed and the colony's haulers take it; the tool's reply names no thing and no prior state, so the caller cannot restore only what it changed
- Evidence: source-trace, read JawaBenchSetForbiddenTool.cs lines 38-54 (sets every forbiddable thing in the rect, reply carries counts only, no ids or prior state) and Utils/colony_holds.py take() and release() (release calls set_forbidden forbidden=False on the whole rect); not run live
- Why this class and action: classed Problem, not rare: auto-forbidden items on a real colony map are ordinary, and the harm is silent drift of a save that later scenes reuse
- Smallest fix: have set_forbidden return the thing ids whose value it actually flipped (was != wanted), and have colony_holds.release pass those ids (a new optional ids parameter) instead of the whole rect
- Cost of the change: touches several-files; revert-commit; regression risk: selftest_stage_colony_holds.py fakes set_forbidden as a per-rect flag (scene_fake.py returns changed:1), so it cannot see this; a fake that keeps per-thing state and a pre-forbidden thing must be added first and seen red

```
foreach (var t in things.ToList())
{
    var comp = (t as ThingWithComps)?.GetComp<CompForbiddable>();
    if (comp == null) { skipped++; continue; }
    comp.Forbidden = forbidden;
    if (comp.Forbidden == forbidden) changed++; else failed++;
}
return new { success = true, changed, failedVerify = failed, skipped, rect };
...
f = call(FORBID, rect="%d,%d,%d,%d" % tuple(rect), forbidden=False)
```

### gm-gate-scanner-red-on-rw17-blocks

- Reason and action: page-or-test-wrong, **return**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchLoadStallProbe.cs`:164-172 (`LoadStallProbe`)
- Promise: "skills/rimbridge-companion/SKILL.md §3: "A companion C# file may not use #else or #elif: selftest_tool_metadata.py models only '#if JAWA_GM_TOOLS ... #endif' and fails the file.""
- Concrete case: since the 1.7 cutover (commit 5212e572cc, 2026-12-04) this file carries `#if JAWA_RW17 ... #else`; gm_gated_names_from_source exits 1 on it (and on JawaBenchInit.cs and three more files with JAWA_RW17), so selftest_tool_metadata_stale.py dies at import with rc 1 and the DLL-surface-equals-source check of selftest_tool_metadata.py cannot run at all
- Evidence: runtime-measurement, ran selftest_tool_metadata_stale.py: rc 1, 'FAIL - unexpected preprocessor symbol in JawaBenchInit.cs'; ran gm_gated_names_from_source on a folder holding only a copy of JawaBenchLoadStallProbe.cs: rc 1, 'unexpected preprocessor symbol ... #if JAWA_RW17'
- Why this class and action: the fix lives in selftest_tool_metadata.py and the skill page, outside this unit, so return; the in-unit file is one measured trigger
- Smallest fix: teach gm_gated_names_from_source to keep a stack of #if symbols and count only regions whose symbol is JAWA_GM_TOOLS (treating #else of a JAWA_RW17 block as ungated), and update the skill page rule to name JAWA_RW17 as modelled
- Cost of the change: touches several-files; revert-commit; regression risk: selftest_tool_metadata_stale.py is the test of the scanner; add a fixture file with a JAWA_RW17 #if/#else around a GM-gated tool and see it red before the change

```
#if JAWA_RW17
                    // .NET 10 has no StackTrace(Thread, bool): another thread's stack cannot be read
                    stackErr = "UNMEASURED: .NET 10 cannot read another thread's stack";
#else
...
            if s.startswith("#if"):
                depth += 1
                if "JAWA_GM_TOOLS" not in s:
                    print("FAIL - unexpected preprocessor symbol in %s: %s\n"
```

### cast-reconciled-property-has-no-reader

- Reason and action: dead, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCastCore.cs`:173 (`Cast.Reconciled`)
- Concrete case: complete reference search: 0 readers of Cast.Reconciled in the repo's code, tests, harness csproj sources and docs; the four selftest projects that compile JawaBenchCastCore.cs do not reference it
- Evidence: source-count, grep -rIn 'Reconciled' over the whole RimMandrake checkout (cs, py, md, csproj) and grep over ~/dev *.cs: the only code hit is the declaration; ISceneCast (JawaBenchSceneTickCore.cs 36-42) does not declare it; no reflection over Cast found; _reconciled itself stays read by Summary()
- Why this class and action: provably dead code is a Problem by the owner's 2026-12-12 ruling; ranked last because its harm is one line of reading
- Smallest fix: delete the one-line property
- Cost of the change: touches lines; revert-commit; regression risk: compile of JawaBench.BridgeTools and the four selftest projects that include JawaBenchCastCore.cs shows nothing reads it

```
public IList<object> Reconciled { get { return _reconciled; } }
```


## Polish (reported once, not acted on alone)

- **invoke-async-without-cancellation-token** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPawnTools.cs`: 24 hops omit cancellationToken against traps.md §3 'always pass cancellationToken': all 18 in PawnTools, DebugActionMenu, Inhabited, Droidworks, 3 in ThingTickTiming; BridgeProbeSelfTest's fake InvokeAsync has no token slot. (classed: the rule is stated, the harm depends on SDK behaviour no one has measured; RimMandrake returns an unproved concern as polish)
- **tick-timing-cleanup-through-main-thread** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchThingTickTiming.cs`:163-213 (`ThingTickTiming`): not handled: after a wait that ended by timeout in a frozen game, the report hop and the finally's UnpatchAll hop queue on the stalled main thread (the traps.md §3 pattern), so the call never returns and Busy stays 1 until restart.
- **pawn-snapshot-hediffs-capped-unflagged** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPawnTools.cs`:153 (`PawnSnapshot`): pawn_get and get_pawns_batch cut hediffs at 40 with no count or truncated flag (the fix Finding #20 made for the pawn listing), and callers treat the list as whole; no recorded pawn over 40 shown yet.
- **pawn-gear-unknown-stuff-becomes-default** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPawnTools.cs`:801-804 (`PawnGear`): A named stuff that is no ThingDef becomes the default stuff (equip) or the generator's pick (wear) with success true, though the 2026-09-09 comment says a named stuff is honoured; no caller passes a bad name.
- **pawn-mental-success-true-when-not-started** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPawnTools.cs`:1997-2028 (`PawnMental`): A refused start returns success true with started false; two callers read success as 'started', which the Description's 'instead of reporting success regardless' invites; no recorded refusal on those paths.
- **force-giver-job-started-with-main-tree** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchForce.cs`:329-330 (`ForceHost.StartGiven`): A JobGiver found in the constant or duty tree starts with p.thinker.MainThinkTree, while the header says it starts as DetermineNextJob does (which passes the tree that gave the job); the effect of the wrong tree is unread.
- **force-start-unguarded-giver-exception** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchForce.cs`:317-330 (`ForceHost.StartGiven`): A mod's job code that throws inside the float-menu action or StartJob escapes the hop, so the order writes no force record, though the Description says every order writes one; no recorded throw.
- **tps-writer-shrink-notice-erased** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsWriter.cs`:384-385 (`Reconcile`): The 'segment shrank under the writer' LastError set in Reconcile is cleared by the same WriteBatch's success (LastError = null), so a replaced or deleted live segment never reaches tps_report.
- **tps-writer-header-overstates-retention-pin** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsWriter.cs`:15-16: The header says 'A current-session file is never deleted', but this process's own closed segments are unpinned and go under cap pressure, as PlanRetention's doc states correctly.
- **archive-tmp-orphan-never-pruned** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsWriter.cs`:557 (`ArchiveLogNow`): not handled: a game killed during a Player.log copy leaves a .archiving_*.tmp of the log's size, and Prune matches only *.log, so each such kill leaks one copy for good.
- **list-things-batch-typo-def-reads-zero** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchBatchReadTools.cs`:83-93 (`ListThingsBatch`): A defName filter that names no ThingDef is not checked, so a typo reads as countMatched 0, which the header says never happens to a target; the single-call twin has the same gap.
- **droid-format-tier-set-unchecked** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDroidworksTools.cs`:95-106 (`DroidFormatTierTool`): action=set returns success true without comparing TierOf after SetTier with the tier asked, so a SetTier that does not take reads as success to a caller that checks only success.
- **find-pawn-ambiguous-name-first-wins** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPawnTools.cs`:65-68 (`FindPawn`): A name shared by two pawns (two colonists with one nickname, unnamed animals of one kind) resolves to the first in list order with no ambiguity refusal, and every pawn tool writes to that pawn.

## Pedantic (3, never acted on)

- needless-async-task-fromresult; set-motive-first-line-unindented; mixed-object-cast-style

## Rejected claims

- **debug-action-menu-not-compile-gated** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDebugActionMenuTool.cs`:118-130: the gate on record is the runtime profile law: JawaBenchSafetyCore.cs lines 114 and 150 put jawa/debug_action_menu in the debug-invoke family that campaign denies, the same as its sibling jawa/debug_actions, which is not compile-gated either

## Reviewer notes (not rendered from findings.json)

- Summary: 3 Problems (2 return, 1 fix), 0 declined, 0 open questions, 13 polish, 3 pedantic, 1 rejected claim.
- Top Problem: set-forbidden-release-allows-what-was-forbidden. jawa/set_forbidden returns counts only, so the colony-hold close un-forbids every thing in the station, including things the colony had forbidden before the scene. That breaks the boundary page's "the things their own state back". Traced from the source only; no live run.
- Token lens: not applicable, because no file in this unit calls a model.
- Skill friction: the standard keeps an unproved claim that has a concrete case as an `unverified` Problem to `measure`, but the RimMandrake appendix says to return it as polish. I followed RimMandrake, so the missing cancellationToken (24 hops) is filed as polish marked could_not_look. Also, the standard's "provably dead code is a Problem" rule puts a one-line unused property in the same Problem count as a real save-drift bug, so read the count together with the rank.
- Unit note: `selftest_tool_metadata_stale.py` is red today (rc 1) because the 1.7 cutover added `#if JAWA_RW17` in five companion files. The failure is not specific to this unit, and every unit that holds one of those files will see it.
