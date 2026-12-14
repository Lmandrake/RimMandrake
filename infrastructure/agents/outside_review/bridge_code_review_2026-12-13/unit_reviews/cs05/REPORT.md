# Code review: Bridge unit cs05: 15 files listed in /Users/mandrake/ClaudeWork/scratch/bridge-scan/units/cs05.txt (JawaBench companion tool files plus two selftest harnesses and one stub file)

- Level and mode: standard, repo
- Reviewer and date: Claude Opus 5.5 subagent (bridge-scan unit cs05), 2026-12-12
- Who waits: an agent or scene driving a live game through rimbridge_client: client timeouts of 15-600 s; ordered_job and do_bill_now cap their own wait at 1-300 s
- Who waits: the game's main thread: every InvokeAsync lambda runs inside a frame, so its whole cost is a frame stall; the bridge watcher kills a game whose frames stop for 60 s
- Who waits: the game's own tick: the awareness Harmony hooks run on every IncidentWorker.TryExecute, Pawn.SpawnSetup and (lazily) PawnGenerator.GeneratePawn
- Who waits: the Python selftest drivers (selftest_stall_probe.py, selftest_stage_ops.py) that parse the two harnesses' 'U name ok|FAIL' lines
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a reply that a calling agent or scene acts on wrongly in ordinary use (a success, count or resume handle that misstates what the game did), a write the reply hides, or a main-thread hold a waiter can notice; a misreport that no caller in the repo or documented use can reach, or a cost nobody has timed, is polish, and a timing near the 60 s watcher or a caller's timeout would move it across.
- Polish/pedantic line: Polish could mislead a caller reading a reply or a tool Description, or the next editor of the tool; a choice with no effect on any reply, game state or reader (a redundant branch, a reply shape that differs only in style) is pedantic.

**Verdict: 1 Problem to act on, 0 declined Problems for a decision, 1 open question, 12 polish lines (none acted on alone), 2 pedantic.**

## Coverage

- Read: all 15 unit files whole, 5,536 lines (wc -l): JawaBenchJobTools.cs, JawaBenchStorytellerTools2.cs, JawaBenchAwareness.cs, JawaBenchDebugActionTools.cs, JawaBenchLordTools2.cs, JawaBenchCacheTools.cs, JawaBenchTextureMemoryTools.cs, JawaBenchWorkGiverProbeTools.cs, StallProbeSelfTest/Program.cs, StageOpsSelfTest/Program.cs, JawaBenchColonyVisibilityTools.cs, JawaBenchRunLockCore.cs, JawaBenchTpsTierTools.cs, JawaBenchLandmarkNameTool.cs, StaticCallArgsSelfTest/ThingResolverStubs.cs; promise sources: skills/rimbridge-companion/SKILL.md (sections 0-5) and references/traps.md section 3; design/specs/2026-11-24-bridge-order-waits/boundary.md; the PROMISES and cancel lines of the other bridge boundary pages; rimflow/roles/code_review.md (rare-failure rule); callers and callees read to trace claims: JawaBenchCompanionSafety.cs 180-262 (run-lock action derivation), JawaBenchStageReadBack.cs (faults), selftest_stall_probe.py 138-155, prove_true_tool_outcomes.py 12 and 74, the repo callers of set_thing_props, set_player_settings, stop_job, do_bill_now and timetable
- Ran: grep counts of InvokeAsync calls without cancellationToken in the unit (16 calls in 5 files); reference searches across /Users/mandrake/dev/RimMandrake for callers of debug_action_yielders, set_thing_props, set_player_settings masterId, visibility_seed_tile_memory and a FactionDef named Player; python3 scripts/review_findings.py lint on this document
- COULD NOT LOOK: what RimBridgeServer's MainThread.InvokeAsync does with a call whose token is not passed when the caller cancels; the SDK ships assemblies only and no game was run (brief is read-only); a live call during a frame stall with and without the token would settle it; every live behaviour in the unit: no game, no build, no harness run under the read-only brief; nothing here is claimed to pass or fail; main-thread time of jawa/world_cache_audit over a whole planet with includeTemps=true; never timed; one timed call on a full-coverage planet would settle it against the 60 s watcher; node counts produced by real [DebugActionYielder] methods; not measured; the yielder finding's case holds for any yielder producing more nodes than the limit

## Problems

### yielder-limit-drops-rows-past-resume

- Reason and action: promise-not-kept, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDebugActionTools.cs`:413-416 (`DebugActionYielders`)
- Promise: "completenessWarning: "TRUNCATED (limit). matches[] is a FLOOR, not a complete list. Re-call with resumeFromType to continue."; resumeFromType parameter: "Index into the type list to resume from, taken from a previous call's resumeFromType.""
- Concrete case: jawa/debug_action_yielders with limit=10 and no query, where the first yielder reached returns more than 10 nodes: matches keeps 10, the rest of that yielder's nodes and every node of the type's later yielders are dropped, and the reply says truncated with resumeFromType = the NEXT type; a caller who resumes as told never receives the dropped nodes, and no field counts them. jawa/debug_actions in the same file keeps every match of a type for exactly this reason (its comments at lines 132-136 and 214-218).
- Evidence: source-trace, traced JawaBenchDebugActionTools.cs 342-435 and 459: the inner limit check breaks only the foreach over one yielder's rows; the method loop goes on invoking the type's remaining yielders and dropping their rows; the for loop then advances i, the top-of-loop check stops with stopReason 'limit', and resumeFromType is set to that advanced i
- Why this class and action: The tool's reply and parameter text are the promise source, and their reader is any caller outside the code. Mapped to RimMandrake's six-field object: promise-not-kept, with the page entry being the completenessWarning text.
- Smallest fix: delete line 415 (the inner limit break) so a type's rows are all kept and the existing top-of-loop check stops on the next type boundary, the invariant jawa/debug_actions already documents and keeps
- Cost of the change: touches lines; revert-commit; regression risk: no offline test covers paging; the only caller in the repo (prove_true_tool_outcomes.py:74) uses a no-match query and cannot see it. A live call with limit=1 and no query, then one resume, goes red before the fix and green after.

```
foreach (var row in produced)
{
    if (limit > 0 && matches.Count >= limit) break;
...
resumeFromType = truncated && i < total ? (int?)i : null,
```


## Open questions (a measurement comes before any fix)

- **main-thread-hop-ignores-cancel** (promise-not-kept, unverified) at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStorytellerTools2.cs`:100-128 (`SpawnMechCluster (one of 16 sites)`): Sixteen main-thread hops drop the caller's cancellation token, which the companion skill requires and an earlier fix (WORKGIVERPROBE_FIX_UNCANCELLABLE_INVOKE) treated as a bug. Whether a cancel is then ignored depends on SDK behaviour not seen here. Needed: with frames held (a long event on the test game), call jawa/set_game_speed with a client timeout of a few seconds; record whether the bridge releases the request on cancel and whether the speed write lands after frames resume; repeat with the token passed
  Why this class: One cause, 16 sites, so one finding. Mapped to RimMandrake's six-field object, an unverified Problem becomes polish that names the missing evidence (project-appendices.md).

## Polish (reported once, not acted on alone)

- **cache-audit-full-planet-unbounded** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCacheTools.cs`:161-164 (`WorldCacheAudit`): The range path is capped at 100,000 ids, but the default whole-planet sweep runs on the main thread with no cap, and with includeTemps it samples the year per tile; whether that nears the 60 s watcher is untimed.
- **yielder-budget-sentence-garbled** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDebugActionTools.cs`:290-293 (`DebugActionYielders`): The Description says 'a WALL-CLOCK BUDGET still applies per yielder invocation is NOT individually bounded', two clauses run together, so a caller can read it as 'each yielder is bounded', the opposite of the truth.
- **timetable-success-ignores-readback** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchJobTools.cs`:1737-1755 (`Timetable`): jawa/timetable returns success=true without comparing readBackAllHours to the request, against the file header's rule that success is the read-back; SetAssignment writes unconditionally, so no wrong reply is known.
- **player-settings-success-ignores-refusal** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchJobTools.cs`:1895-1927 (`SetPlayerSettings`): A refused Master write and a MapHeld-null area no-op both reply success=true with only a note; no repo caller passes masterId, and the one area caller (dn_social_wall.py:713) uses a spawned pawn.
- **thing-props-partial-write-before-refusal** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStorytellerTools2.cs`:444-487 (`SetThingProps`): not handled: a call that sets quality and then names an unknown faction or style returns Fail after quality was written, the defect configure_bill was fixed for; every repo caller passes one field.
- **thing-props-success-when-all-skipped** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStorytellerTools2.cs`:503-520 (`SetThingProps`): A call whose every field was skipped (no CompStyleable, no CompQuality) replies success=true, and the FlowWorks stage scripts count any reply that is not success:false as styled.
- **work-priority-initializes-before-refusal** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchJobTools.cs`:1521-1531 (`SetWorkPriority`): EnableAndInitializeIfNotAlreadyInitialized runs before the disabled-work refusal, whose text says 'Nothing was written'; on a pawn with uninitialized work settings that is untrue.
- **paint-area-creates-before-refusal** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchJobTools.cs`:777-812 (`PaintArea`): not handled: createIfMissing with clearAreaFirst and an out-of-bounds rect creates the Allowed area, then refuses 'nothing was cleared', using up one of ten area slots; no caller found passes that mix.
- **set-draft-changed-ignores-fire-policy** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchJobTools.cs`:1674 (`SetDraft`): changed compares only the drafted state, so a call that changes only FireAtWill on an already-drafted pawn reads changed=false.
- **visibility-report-unchecked-reflection** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchColonyVisibilityTools.cs`:80-97 (`VisibilityReport`): GetField/GetProperty/GetMethod results are dereferenced unchecked, so a renamed Visibility field throws a raw NullReferenceException in place of a Fail that names it, unlike the null-checked handles in JawaBenchCacheTools.cs.
- **patrol-lord-save-needs-companion** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchLordTools2.cs`:60-83 (`LordJob_Patrol`): A save taken while a jawa/pawns_patrol_route Lord lives scribes LordJob_Patrol, a companion type, so loading it without the companion DLL presumably errors on that Lord; untested and unstated in the Description.
- **stall-selftest-ends-count-order** at `src/RimMandrake/bridgetools/StallProbeSelfTest/Program.cs`:83-84 (`ProbeOutsideTickList`): The check ProfilerSeam.Ends == 1 holds only while this is the first unit to call TlFin, because Fresh() does not reset Ends; a unit inserted ahead of it would go red falsely (stub not read).

## Pedantic (2, never acted on)

- set-draft-redundant-hasvalue-check; landmark-rename-own-failure-shape

## Rejected claims

- **debug-actions-off-main-thread** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDebugActionTools.cs`:101-106 (`DebugActions`): A deliberate design that the code records: the walk touches no Map, Pawn or Thing, and running it on the main thread is the wedge that item DEBUG_ACTION_SEARCH_WEDGES_BRIDGE_1 exists to remove (lines 39-41 and 101-105).

## Summary

- Counts: 1 verified Problem (fix), 1 unverified Problem (measure), 12 polish, 2 pedantic, 1 rejected claim.
- Top Problem: `yielder-limit-drops-rows-past-resume`. In `jawa/debug_action_yielders`, when the limit fills partway through a type, the nodes left in that type are dropped, and `resumeFromType` points past them. The smallest fix deletes one line (415).
- Token lens: not applicable; no file in the unit calls a model.

## Skill friction

- RimMandrake's appendix says an unverified Problem is returned as polish inside RimMandrake. The skill's linter and render keep it as a Problem with the action `measure`. `main-thread-hop-ignores-cancel` stays in the skill's form, and its `class_reason` gives the RimMandrake mapping. Whoever files it in RimMandrake should record it as polish that names the missing measurement.
- The brief's done mode is `report` (read only), so the selftest harnesses could not be run. Every live claim is static, and the coverage says so.
