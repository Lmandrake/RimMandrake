# Code review: RimMandrake Bridge unit cs06 (15 files under src/RimMandrake/bridgetools/, listed in /Users/mandrake/ClaudeWork/scratch/bridge-scan/units/cs06.txt), repo at a61911e73b

- Level and mode: standard, repo
- Reviewer and date: claude-opus-5.5 (bridge-scan unit cs06), 2026-12-12
- Who waits: an agent driving the live game through a jawa/ tool call: waits one round trip, and the game thread is held for the whole InvokeAsync lambda
- Who waits: the game itself, on every job start, job end and reservation once the cast taps are on (JawaBenchCast), and on every frame while jawa/health is armed (JawaBenchHealth RootPrefix)
- Who waits: Python proofs and validations (Stillsand, Graffiti, Wastes, Warcasket, GimmeSomeSlack, FlowWorks) that call weather_set, set_pollution, battery_set and fire_raid
- Who waits: the offline harnesses (CastTracksSelfTest, StartFlowSelfTest, TpsMathSelfTest) run by their selftest_*.py drivers
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a wrong success or answer, traced in the source, that an agent or Python caller acts on in ordinary play, or a game-thread cost with a measured or source-counted size; a field ResultDescription already documents, a cost with no count, and a failure no caller produces are polish; a recorded caller acting on the field, or an alloc_probe count, would move a finding up.
- Polish/pedantic line: Polish changes what a later caller or editor would do (a wrong word in a tool Description, a swallowed error a caller could read as an answer, an unmeasured hot-path cost); pedantic is local style with no effect on any call, run or reader (reflection over an anonymous object to read its own field, a local's name, a repeated LINQ predicate that cannot diverge).

**Verdict: 2 Problems to act on, 0 declined Problems for a decision, 1 open question, 10 polish lines (none acted on alone), 3 pedantic.**

## Coverage

- Read: all 15 files of the unit, whole: JawaBenchEventTools.cs (1655 lines), JawaBenchWorldEdit2.cs, JawaBenchAwarenessTools.cs, JawaBenchStartFlowTools.cs, CastTracksSelfTest/Program.cs, JawaBenchSceneRunnerCore.cs, JawaBenchCast.cs, JawaBenchHealth.cs, JawaBenchAllocCore.cs, JawaBenchUIRootTools.cs, JawaBenchHookGuard.cs, StartFlowSelfTest/Program.cs, TpsMathSelfTest/Program.cs, UnitsRetention.cs, UnitsArchive.cs; skills/rimbridge-companion/SKILL.md and references/traps.md section 3; skills/rimbridge/SKILL.md line 184 and references/traps/calling.md (unknown parameter names); outside the unit, to trace claims: JawaBenchCastCore.cs Taps (Record, RecordStart/End/Reserve, Wanted), JawaBenchMapTools.cs TryRect, rimbridge_client.py unknown-parameter check (1455-1476), Utils/selftest_start_flow_core.py, Ignition kernel members the extinguish reflection names, design/specs/2026-11-23-bridge-v2/boundary.md CAST TRACKS section, design/Jawa/reviews/COMPANION_HARDENING_AUDIT_2026-09-09.md finding 5; grep of src/**/*.py for the Python callers of every gated tool in JawaBenchEventTools.cs and of weather_set, set_pollution, battery_set, pawn_origin
- Ran: grep counts only (read-only): InvokeAsync call sites with and without the cancellationToken argument in each file of the unit; reference counts for the helpers of HookGuard, Cast, AllocCore, SceneRunnerCore, StartFlow and Health
- COULD NOT LOOK: what RimBridgeServer.Sdk's ctx.MainThread.InvokeAsync does with a cancelled token, and whether the bridge cancels the token on a client timeout; the SDK DLL and source are not on this Mac (the csproj takes it from $(RimBridgeSdkDir)); read the SDK and run a stalled-main-thread timeout test on a live game; bytes allocated per game tick by the cast taps outside a run; no live game here (review is read-only); run jawa/alloc_probe on a colony after one jawa/run_until with a cast; main-thread wall time of jawa/forecast_incidents at numTestDays=1000; no live game; time one call at 15, 100 and 1000 days; the C# harnesses were not built or run (done=report, no builds); no test is claimed to pass

## Problems

### weather-set-description-names-a-missing-parameter

- Reason and action: page-or-test-wrong, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchEventTools.cs`:230, 319-322 (`WeatherGet note; WeatherSet Description`)
- Promise: "companion design rule 3: "Put the trap in the Description. The tool description is where a future caller actually looks.""
- Concrete case: An agent that follows the Description and calls jawa/weather_set weather=Clear lock=true: through rimbridge_client.py the call is refused with UnknownParameterError (a wasted round trip and a confusing refusal of the advice the tool itself gave); through any route without the client's schema check the bridge drops lock, the tool does a plain TransitionTo, returns success:true, and WeatherDecider rerolls the weather when its duration runs out, which is the exact trap the Description warns about.
- Evidence: source-trace, read JawaBenchEventTools.cs: the Description at 319-322 and the weather_get note at 230 both say lock=true; the only lock parameter is lockWeather (328). rimbridge SKILL.md:184 says an unknown parameter name is dropped before the tool runs; rimbridge_client.py:1469-1476 raises UnknownParameterError for it when the schema is readable. Every in-repo Python caller (14 call sites) already uses lockWeather=True.
- Why this class and action: kept a Problem though in-repo Python callers are correct, because the Description's reader is every future caller (a promise whose reader is outside the reviewed code) and the raw route loses the lock with success:true
- Smallest fix: change 'lock=true' to 'lockWeather=true' in the two strings at 230 and 320 (the C# name cannot be 'lock' without @lock, so fix the words, not the parameter)
- Cost of the change: touches lines; revert-commit; regression risk: none to behaviour: two string literals; the BRIDGE_CAPABILITY_ROSTER.md row 225 and archived evidence logs carry the same wrong words and are left as history

```
note = "TransitionTo does not HOLD - WeatherDecider rerolls when the duration expires. Use jawa/weather_set lock=true.",
...
"curWeatherAge passes curWeatherDuration. Pass lock=true to register a " +
...
[ToolParameter(Description = "Register a permanent forcing condition instead of a transition.")] bool lockWeather = false,
```

### social-marry-reports-success-when-no-ceremony-started

- Reason and action: false-report, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchEventTools.cs`:1402-1417 (`SocialMarry`)
- Concrete case: jawa/social_marry pawn=A otherPawn=B ceremony=true while A is drafted: the pair's Spouse relation is destroyed and Fiance set, no ceremony lord is created, and the result reads success:true, married:false, ceremonyStarted:false; a caller that branches on success records a wedding that never began and leaves the pair demoted from Spouse to Fiance.
- Evidence: source-trace, read JawaBenchEventTools.cs 1395-1421: with ceremony=true the Lover/Spouse relations are removed and Fiance added, TryStartMarriageCeremony returns false for a drafted, asleep, bleeding or in-lord fiance, a note is added, and the return still has success = true. Siblings in the same file (social_gathering_start 1330, ritual_start 1527, map_fire 1033, map_skyfaller 1150) make success the read-back outcome since the 2026-09-09 hardening; COMPANION_HARDENING_AUDIT_2026-09-09.md finding 5 asked for the same here. grep found no Python caller of jawa/social_marry.
- Why this class and action: no recorded caller exists, so the consumer is an agent driving the tool; if the owner rules that rimbridge's 'success: true is not evidence' is the whole contract, this drops to polish
- Smallest fix: success = ceremony ? started : married
- Cost of the change: touches lines; revert-commit; regression risk: no offline test covers the tool and no Python caller reads its success; a live proof is owed by the project's 'prove it' bar

```
started = map.lordsStarter.TryStartMarriageCeremony(a, b);
if (!started)
    notes.Add("TryStartMarriageCeremony returned FALSE. ...
...
success = true, ceremony, married, ceremonyStarted = started, notes,
```


## Open questions (a measurement comes before any fix)

- **invoke-async-drops-the-cancellation-token** (promise-not-kept, unverified) at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchEventTools.cs` (`13 InvokeAsync sites; also JawaBenchStartFlowTools.cs (3), JawaBenchWorldEdit2.cs (6), JawaBenchUIRootTools.cs (2)`): 24 call sites break the companion's own 'always pass the token' rule; whether that ever double-runs a tool depends on SDK behaviour not visible here. Needed: read RimBridgeServer.Sdk InvokeAsync(Func<T>, CancellationToken) to learn whether a cancelled token removes a queued item and whether the bridge cancels it on client timeout or disconnect; then on a live game stall the main thread, let a client time out on a write tool, and count executions
  Why this class: unverified Problem with a stated case; under RimMandrake's own mapping (project-appendices.md) it is returned as polish naming this measurement. The same gap is fleet-wide in the companion (about 112 of 555 sites pass the token), outside this unit

## Polish (reported once, not acted on alone)

- **cast-taps-build-every-row-before-the-cast-check** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCast.cs`:131-158, 191-206: Once on, the taps stay on; every game-wide job start and reservation builds giver, target and the JSON field string (JawaBenchCastCore.RecordStart/RecordReserve) before Record drops it as outside or notCast.
- **social-list-ritual-walk-error-swallowed** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchEventTools.cs`:1230-1243: A throw in the ritual walk goes only to Log.Warning, so rituals[] and ritualCount under-count with success:true; weather_get in the same file was fixed for exactly this with readErrors[].
- **gathering-start-throw-reads-as-gate-refusal** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchEventTools.cs`:1308-1315: force=false swallows a CanExecute throw (catch { }) and reports the game-condition gate list as the reason, the same ignorance-as-refusal social_list fixed with checkError.
- **social-cancel-success-ignores-remove-errors** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchEventTools.cs`:1642-1649: success stays true when removeErrors is non-empty or a lord survived RemoveLord; documented in ResultDescription, but unlike map_fire's success = failed == 0.
- **fire-raid-any-new-window-reads-as-blocked** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchEventTools.cs`:663: not handled: a delayed-arrival raid (0 pawns this instant) during which any window opens, such as the debug log on an error, reports blockedByDialog:true and success:false.
- **read-only-raid-preview-advances-verse-rand** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchEventTools.cs`:265-268, 583-586: raid_preview says Read-only but RandomElementWithFallback draws from Verse.Rand (not checked against decompiled source), moving the RNG stream a determinism-sensitive scene run tracks.
- **ignition-reflection-miss-reads-as-zero-cleared** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchEventTools.cs`:857-925: not handled: if Ignition renames fireEdge, Fires, Extinguish, X/Y or Source, each lookup breaks or skips silently and map_fire reports ignitionFrontExtinguished 0 with no error; names match today.
- **forecast-day-cap-unmeasured** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldEdit2.cs`:558-561: The 1000-day cap names its danger (a wedged main thread) but no timing shows 1000 days itself stays within any caller's patience.
- **thing-explain-id-scans-every-thing** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchAwarenessTools.cs`:290: An id lookup walks listerThings.AllThings on every map on the game thread; an interactive call, size not measured, so no waiter is shown to feel it.
- **start-site-reassert-cannot-span-a-frame** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStartFlowTools.cs`:218-228: WriteUntilReadBack re-writes inside one main-thread call, so it cannot cure a per-frame overwrite; the 2026-10-20 cause of the -1 read-back is not named, so the retry's value is unshown.

## Pedantic (3, never acted on)

- anonymous-object-read-by-reflection; hostile-faction-predicate-repeated; paused-two-local-name

## Rejected claims

- **extinguish-leaves-a-stale-ember-arrival** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchEventTools.cs`:919-923: RM_EmberKernel.cs:347-349 pops an arrival and skips it when its serial is no longer in Flights, so the stale heap entry does nothing.
- **ignition-reflection-names-have-drifted** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchEventTools.cs`:849-917: Every name exists today: fireEdge/embers fields (Ignition Fire.cs:16-17), Of(Map) (RM_IgnitionMapComponent.cs:24), Fires (RM_FireEdgeKernel.cs:88), one Extinguish(Cell2) overload (:199), Cell2.X/Y (RM_IgnitionTypes.cs:10-11), Flights dictionary (RM_EmberKernel.cs:89), EmberFlight.Source (:14).
- **start-flow-harness-exits-zero-on-fail** at `src/RimMandrake/bridgetools/StartFlowSelfTest/Program.cs`:115: The driver src/RimMandrake/Utils/selftest_start_flow_core.py judges the printed lines (22, 45-55): any FAIL line or a short U-count returns 1, so the exit code is not the verdict.

## Summary

- Counts: 2 Problems (both verified, both `fix`, each a few lines in JawaBenchEventTools.cs), 1 unverified Problem (`measure`), 10 polish, 3 pedantic, 3 rejected.
- Top Problem: `weather-set-description-names-a-missing-parameter`. The weather_set Description and the weather_get note tell callers `lock=true`, but the parameter is `lockWeather`. Through the client that call is refused. Through any route without the schema check the lock is dropped silently and the result still reads success:true.
- Token lens: not applicable; nothing in the unit calls a model.

## Skill friction

- RimMandrake's appendix says to return an unproved concern as polish, while this skill keeps it as an `unverified` Problem. I followed this skill for `invoke-async-drops-the-cancellation-token` and wrote the RimMandrake mapping into its `class_reason`. A unit brief for this project should say which rule wins.
- `lines` must be text, but one cause at several non-adjacent sites (24 InvokeAsync sites across 4 files) has no clean place to go. I used `symbol` to list the per-file counts.
- No outcome ledger was written, because nothing is settled under done=report.
