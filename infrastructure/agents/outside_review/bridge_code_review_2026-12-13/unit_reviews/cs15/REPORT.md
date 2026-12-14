# Code review: RimMandrake Bridge unit cs15: 15 files under /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools (JawaBenchGroupTools, Vitals, DebugGems1, ReviewLabels, TpsTier, StoryTools, TpsWatchdog, TestHooksSelfTest, HealthSelfTest, WreckReadsCore, StartFlowCore, HarmonyInspect, TargetFuelTools, HudLease, ColonyNameTool)

- Level and mode: standard, repo
- Reviewer and date: Claude Opus 5.5 subagent (bridge-scan cs15), 2026-12-12
- Who waits: an agent calling a jawa/ tool over GABP: every tool body runs on the game's main thread inside ctx.MainThread.InvokeAsync, so the whole game waits for the body
- Who waits: the game itself, every tick: the vitals DoSingleTick prefix/postfix and the TPS tier's Verse.Log prefixes run on the per-tick path while armed
- Who waits: belt_watchdog and game_watcher (external): read hb_<session>.json, rewritten every 5 s by the watchdog thread
- Who waits: the owner at a review map: sees the review labels and signs a save carries
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a wrong answer, a false report or misleading tool text that an agent driving the live game acts on, shown by a recorded run, item or transcript, or provably dead code; a loud refusal, a cost with no measurement, or a case nobody was shown to produce is polish, and by the RimMandrake rule an unproved concern is polish naming its missing evidence. A recorded run of the failure would move a polish line up.
- Polish/pedantic line: Polish has a plausible effect on how a caller reads a tool result, on what the owner sees, or on the next editor of the file; a wording, dead branch or result-shape choice with no effect on any call result or reader is pedantic.

**Verdict: 2 Problems to act on, 0 declined Problems for a decision, 0 open questions, 12 polish lines (none acted on alone), 3 pedantic.**

## Coverage

- Read: all 15 files of units/cs15.txt, whole (5,444 lines); skills/rimbridge-companion/SKILL.md section 3 (the eleven design rules); src/RimMandrake/Utils/rimbridge_client.py lines 880-935 (RETIRED_TOOLS); design/RimMandrake/bridge_system.md rows S14 and P37; JawaBenchSafetyCore.cs CampaignDenied table, JawaBenchVitalsTools.cs safe_advance description and AdvanceJson, JawaBenchRandTrace.cs Enter/Exit, src/RimMandrake/Utils/modcheck/reviewmap.py save_keeper/write_signs; conversations/2026-11-06-0423-ff1dbc91.md line 80 and design/RimMandrake/fast_testing_2026-11-05/scored_judge2.md line 42
- Ran: git grep reference searches over the tracked RimMandrake checkout: hot_reload_defs, prevspeed (case-insensitive), make_empty_room, tale_record, ideo_role_assign, lord_pawn_move, name_colony, explosion_at damAmount, review_label save_sidecar/clear, vitals_settings, hb_ readers; python3 scripts/review_findings.py lint on this document
- COULD NOT LOOK: per-tick and per-second cost of the vitals Census/ThreatPass and the TPS tier log prefixes on a populated colony; read-only brief, no live game; needed: jawa/vitals channel meters or src/RimMandrake/Utils/perf/vitals_overhead.py on a populated save; engine behaviour the code relies on (GenExplosion.DoExplosion with damAmount 0, GenDebug.ClearArea internals, which ritual PreceptDefs share a defName prefix); no decompiled 1.6 source on this machine and rimsage not consulted; needed: a rimsage read of those methods and defs; whether File.Replace fails on Windows while game_watcher holds hb_<session>.json open; this Mac has no Windows game; needed: a loop of reads beside the watchdog on the game host

## Problems

### hot-reload-description-sells-retired-tool

- Reason and action: page-or-test-wrong, **fix**
- Where: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDebugGems1.cs`:47, 499-539 (`HotReloadDefs`)
- Promise: "skills/rimbridge-companion/SKILL.md rule 3: "Put the trap in the Description. The tool description is where a future caller actually looks.""
- Concrete case: The owner retired the tool on 2026-09-03 after it hung a 589-mod game for 5 minutes and broke all pawn generation (rimbridge_client.py RETIRED_TOOLS, bridge_system.md S14), and the tool was observed running live (BRIDGE_DEBUGACTION_SWEEP_GEMS_1.md:135, then HOT_RELOAD_DEFS_BREAKS_PAWNGEN_1). The Description a caller reads still stars the tool, calls it never observed and asks the next live pass to prove it. On 2026-11-06 a fresh agent ranked 'Use the existing, unused jawa/hot_reload_defs for XML-only changes' 7th of its top 8 speed-ups (conversations/2026-11-06-0423-ff1dbc91.md:80), and a later judge had to correct it (scored_judge2.md:42). The ResultDescription also names a `threw` field that the code never returns: a throw comes back through Fail.
- Evidence: source-trace, read the Description at JawaBenchDebugGems1.cs 499-520 and the header line 47; read the retirement in rimbridge_client.py 888-902 and bridge_system.md S14; read the PASS record in infrastructure/state/items/closed/BRIDGE_DEBUGACTION_SWEEP_GEMS_1.md:135; read the 2026-11-06 recommendation in conversations/2026-11-06-0423-ff1dbc91.md:80 and its correction in scored_judge2.md:42
- Why this class and action: Described as page-or-test-wrong, not stale-requirement: the owner chose to keep the tool built for a sanctioned re-test on the minimal list (RIMBRIDGE_ALLOW_RETIRED), so deleting the tool is P37's decision, and this finding fixes only the text.
- Smallest fix: Rewrite the Description to start 'RETIRED by the owner 2026-09-03 (hung a 589-mod game, broke pawn generation; evidence HOT_RELOAD_DEFS_BREAKS_PAWNGEN_1; the client refuses it unless RIMBRIDGE_ALLOW_RETIRED names it, minimal list only)', drop the star and the 'never observed' sentence, correct the ResultDescription to 'success, note, ticksGame', and mark the header line 47 retired. Name only exact jawa/ tool names, because build.py scans the assembly for them.
- Cost of the change: touches lines; revert-commit; regression risk: No test reads this Description. build.py's scan of jawa/ literals is the one check that sees the change: write no partial jawa/ name. This fix does not remove reachability through Lua or ctx.Tools, which is already recorded as bridge_system.md P37 (delete the tool or #if it out).

```
//            jawa/hot_reload_defs (a maintenance/dev operation, not an incident -
...
"⭐ PlayDataLoader.HotReloadDefs() - the engine's OWN mechanism for reloading " +
"every active mod's Defs from XML on a LIVE running game, no restart. Read in " +
...
"NEVER OBSERVED RUNNING through this bridge - the single highest-value thing " +
"to prove on the next live pass.",
ResultDescription = "success, threw (if HotReloadDefs itself threw synchronously), ticksGame.")]
```

### safe-advance-prevspeed-never-read

- Reason and action: dead, **return**
- Where: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitals.cs`:773 (`JawaBenchSafeAdvance.Run.PrevSpeed`)
- Concrete case: Reference search, scope the whole tracked checkout including docs and the Python driver: Run.PrevSpeed is written once at JawaBenchVitalsTools.cs:256 and never read. Finish (JawaBenchVitals.cs 873-875) leaves the game Paused, so a reader who sees the field expects a speed restore that never happens.
- Evidence: source-count, case-insensitive git grep for prevspeed over every tracked file of the RimMandrake checkout (cs, py, md, json): two hits for Run.PrevSpeed, one declaration and one write; the other hits are separate private fields in JawaBenchFlowWorksPlaytest.cs and JawaBenchGssPlaytest.cs. AdvanceJson (JawaBenchVitalsTools.cs 142-148) names its fields explicitly and does not reflect over Run
- Why this class and action: Returned, not fixed in place, only because the two lines sit in two files; the change is two deletions in one assembly.
- Smallest fix: Delete the field at JawaBenchVitals.cs:773 and the initializer at JawaBenchVitalsTools.cs:256.
- Cost of the change: touches several-files; revert-commit; regression risk: None functional: nothing reads it. The companion build is the only check.

```
internal TimeSpeed PrevSpeed;
...
TimeException = exc, PrevSpeed = tm.CurTimeSpeed,
```


## Polish (reported once, not acted on alone)

- **clear-area-live-result-is-the-prediction** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDebugGems1.cs`:114-125 (`ClearArea`): clear_area with dryRun=false reports the pre-call list as destroyed[] and destroyedCount, with no read-back of which things are actually gone (companion rule 2, read back).
- **make-empty-room-floors-the-edge** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDebugGems1.cs`:248-254 (`MakeEmptyRoom`): The Description says roof and floor every interior cell, but the loop covers the whole rect, walls included, so cellsFloored is the rect area (12 for a 4x3 room whose interior is 2).
- **make-empty-room-success-ignores-unplaced-walls** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDebugGems1.cs`:240-258 (`MakeEmptyRoom`): success is true even when TryPlaceThing failed on some edge cells; only a smaller cellsWalled shows it, with no refused[] list (companion rule 1). No run was seen where a wall failed.
- **explosion-zero-damage-reported-as-default** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDebugGems1.cs`:347-348, 386-398 (`ExplosionAt`): damAmount=0 goes to DoExplosion unchanged, but the result reports damType.defaultDamage; if the engine defaults only negatives, the blast does 0 damage while the result says otherwise. Every caller found passes 1.
- **exact-defname-not-preferred-in-role-and-ritual-match** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGroupTools.cs`:961-971 (`IdeoRoleAssign (and DebugGems1.cs IdeoRitualObligationRemove 447-452)`): Exact defName, defName substring and label substring form one OR, so an exact defName that is a prefix of another (Funeral vs FuneralNoCorpse, defNames unverified) is refused as ambiguous, with no way to pick it; the refusal is loud.
- **faction-by-def-takes-the-first** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGroupTools.cs` (`FirstFactionOfDef callers`): not handled: a world with two factions of one FactionDef; every faction tool silently acts on the first one, and a caller cannot name the second (companion rule 8, assert identity).
- **review-label-stale-sidecar-on-empty-resave** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchReviewLabels.cs`:119-121 (`WriteSidecar`): not handled: saving a name whose labels were cleared, or while another map is current, writes nothing and leaves the old sidecar, so the next load brings back labels the save no longer had.
- **heartbeat-copy-fallback-not-atomic** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsWatchdog.cs`:330-334 (`WriteHeartbeat`): not handled: when File.Replace throws, the fallback File.Copy overwrites the live file in place, which breaks the summary's promise that a reader never sees a half-written heartbeat; the next write 5 s later repairs it.
- **vitals-switch-file-removal-keeps-channels-off** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitals.cs`:179 (`LoadSwitches`): Deleting vitals_settings.json does not restore the default all-on: LoadSwitches returns early, so a channel switched off at an earlier arm stays off until restart (the status still says off, not 0).
- **paused-samples-run-threat-pass-every-second** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchVitals.cs`:389, 596-597 (`Sample`): Every non-t60 sample runs ThreatPass, and a paused armed game takes one such sample every wall second, so the building scan runs about once a second while nothing changes; its cost has not been measured.
- **harmony-patches-note-merges-unresolved-type** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHarmonyInspect.cs`:158-161 (`HarmonyPatches`): A misspelled type and an unpatched type give the same success answer with methodCount 0; the note names both causes but does not resolve the type (AccessTools.TypeByName) to say which one it was.
- **colony-found-no-tile-check** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGroupTools.cs`:577-590 (`ColonyFound`): not handled: AddNewHome is called on any in-range tile, water or impassable included, with no check before the call (companion rule 7); no caller was seen to pass such a tile.

## Pedantic (3, never acted on)

- threat-detail-dead-ternary; raid-shape-description-field-count; name-colony-result-shape

## Rejected claims

- **harmony-inspect-off-main-thread** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHarmonyInspect.cs`:88-95: A deliberate choice recorded at lines 88-91: the call reads only Harmony's static patch registry over MethodBase objects and touches no Map, Pawn or Unity object, so it skips the main-thread hop and cannot stall the game. Whether that registry read is thread-safe was not checked here.
