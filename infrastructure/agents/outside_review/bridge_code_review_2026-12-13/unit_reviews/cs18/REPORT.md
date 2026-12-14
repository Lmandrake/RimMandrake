# Code review: RimMandrake Bridge unit cs18: 16 files of src/RimMandrake/bridgetools (JawaBench.BridgeTools: PawnKitTools, Hands, VitalsCore, AllocProbe, AwarenessCore, PathCore, PatchSwitch, SeedFoilTools, DeviationCore, GenTools2, SessionHealth, PaintTools, CathedralAttitudeTools, CanonicalSaves; TpsMathSelfTest: UnitsCompTiming, UnitsStages)

- Level and mode: standard, repo
- Reviewer and date: Claude Opus 5.5 (bridge-scan unit agent), 2026-12-12
- Who waits: every jawa/ tool body: RimWorld's main thread for the length of the hop (the whole game stalls), and the calling agent waits on the bridge reply
- Who waits: jawa/run_until status and jawa/session state: polled by a driving agent, each poll one main-thread hop
- Who waits: jawa/read_paths and jawa/act_batch: one hop per call; read_paths also feeds run_until's per-tick tracks through JawaBenchPathCore.Read
- Who waits: JawaBenchSessionHealth.Fields: once a minute on the main thread, from the TPS sampler's context row
- Who waits: JawaBenchAllocProbe hooks: every metered component tick, every DoSingleTick and every frame during a window of up to 60 min; inert afterwards
- Who waits: JawaBenchVitalsCore and JawaBenchAwarenessCore: pure rules called from per-tick, per-sample (60 ticks) and per-wall-pass (250 ms) hooks
- Who waits: jawa/map_seed_foil: one manual call that blocks the main thread for a whole map generation (its Description says so)
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a reply an agent driving the live game would act on wrongly in ordinary play (a broken Description promise, a false success, a false 'clean' or 'NONE'), lost state that nothing regenerates, or a main-thread cost on a recurring path (per tick, per frame, a polled status) at a size the frame budget notices; a manual one-off cost, a loud refusal, or a failure the reply itself names is polish. A finding moves up when a caller is shown acting on the wrong field, and down when the reply already carries the fact the caller needs.
- Polish/pedantic line: Polish has a plausible effect on a caller's next decision, on a scene's game state, or on the next editor of the file (an input dropped without a refusal, a mutation left behind by a refusal, a cache with no bound); a choice with no effect on any reply, game state or reader is pedantic.

**Verdict: 1 Problem to act on, 0 declined Problems for a decision, 2 open questions, 9 polish lines (none acted on alone), 2 pedantic.**

## Coverage

- Read: all 16 files of /Users/mandrake/ClaudeWork/scratch/bridge-scan/units/cs18.txt, whole (5,522 lines); skills/rimbridge-companion/SKILL.md and references/traps.md section 3 (promises and traps); callers and callees traced for claims: JawaBenchHandsCore.cs (Open, Finish, StartRun), JawaBenchDeviations.cs (ApplyPlan, ApplySettings), JawaBenchPatchSwitchCore.cs (Counters, CountRefusal), JawaBenchAllocCore.cs (Landing, Trigger), RustCathedral/Source/Hum/RM_MapComponent_BiomeAttitude.cs (GetStage, SetStage, Notify_StageChanged, GetBand, header), Pyrelands/validation.py (map_seed_foil and split_stack callers), Contagion/validation.py (inventory_transfer caller), bridgetools/prove_alloc_probe.py, Utils/game_health_check.py and game_health_thresholds.json (logErr reader), Utils/selftest_tps_record.py (stages-* assertions), DeviationSelfTest/Program.cs (journal unit), design/RimMandrake/companion_handshake.md (priorJournal promise), design/specs/2026-11-23-bridge-v2/boundary.md (patch_switch page)
- Ran: grep reference searches across src/RimMandrake for callers of the reviewed tools and members; python3 scripts/review_findings.py lint and render on this document; no RimMandrake code was run: done=report, read only, no build and no game
- COULD NOT LOOK: GC landings per alloc_probe window of 10-60 min; no live game run (read-only review); count `landings` in a 60-min jawa/alloc_probe read at speed 3 on the full list; engine behaviour quoted from memory or from mod comments, not opened in decompiled 1.6 here: Map.FillComponents instantiating every MapComponent subclass (taken from the RM_MapComponent_BiomeAttitude header comment), CompForbiddable.PostSplitOff copying the flag, ThingOwner.GetCountCanAccept on a pawn inventory; read each in RimSage before acting on the findings that cite them; whether any preflight program reads the deviation receipt's priorJournal; only design/RimMandrake/companion_handshake.md names it and no Python reader was found in src; search the bridge client and test-queue worker by name; main-thread time of a jawa/read_paths rect read over a whole map with [cell]; no game; time one 250x250 read

## Problems

### cathedral-stage-present-on-every-map

- Reason and action: promise-not-kept, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCathedralAttitudeTools.cs`:78-101 (`CathedralAttitudeSetStage`)
- Promise: ""present=false (not an error) when the mod is not loaded, no current map exists, or the map's biome has no matching RM_BiomeAttitudeDef (every biome but the Cathedral today).""
- Concrete case: With mandrake.utinni.rustcathedralhum loaded and the current map on any non-Cathedral biome (a temperate forest), jawa/cathedral_attitude_set_stage stage=2 returns success=true, present=true, stage=-1, displayBand=-1, and writes comp.stage=2 into that map's saved component (Scribe_Values 'stage'). The promise says present=false for exactly this map. The component is never null when the mod is loaded, so the null branch the comment relies on never runs.
- Evidence: source-trace, read JawaBenchCathedralAttitudeTools.cs 78-101 and RM_MapComponent_BiomeAttitude.cs: the header (lines 16-21) says FillComponents puts the component on every map; GetStage (292-296) returns -1 when GetDef() is null; SetStage/Notify_StageChanged (299-307) writes `stage = newStage` before its def check
- Why this class and action: The reader of the Description is an outside caller (the GM blackboard and agents; tool_schemas.json lists the tool), so the promise counts with no Python caller in scope (ruling: a promise whose reader is outside the reviewed code). Inside RimMandrake this maps to reason promise-not-kept with the Description as page entry.
- Smallest fix: Before SetStage, call GetStage(map); when it returns -1, return the existing present=false reply ('no RM_BiomeAttitudeDef targets this map's biome') and do not call SetStage; correct the comment.
- Cost of the change: touches lines; revert-commit; regression risk: no test covers this tool (no Python caller found; only Utils/northstar_driver/tool_schemas.json lists it); a live check on a non-Cathedral map is the red test, and an offline one is not possible for a reflection-only Verse tool

```
object componentObj = map.GetComponent(compType);
if (componentObj == null)
{
    // FillComponents instantiates every MapComponent subclass on every
    // map (see that class's own header comment), so a null here means
    // the map genuinely has no attitude def match
...
setStageMethod.Invoke(null, new object[] { map, stage });
int readBackStage = (int)getStageMethod.Invoke(null, new object[] { map });
...
return (object)new
{
    success = true,
    present = true,
```


## Open questions (a measurement comes before any fix)

- **alloc-landings-cap-reads-none** (false-report, unverified) at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchAllocProbe.cs`:370-381 (`FrameFinBody`): Landings past the 400 cap are dropped silently, so the trigger line can read NONE for a window whose slow GC was never kept. Needed: read `landings` count from a 60-min jawa/alloc_probe window at speed 3 on the full mod list; if it can pass 400, count dropped landings and make Trigger say UNKNOWN when any were dropped
  Why this class: The case is stated and only its reachability is open, so this skill keeps it an unverified Problem; RimMandrake's own method returns an unproved concern as polish naming the missing count.
- **deviation-undo-deletes-prior-journal** (data-loss, unverified) at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDeviationCore.cs`:216-220 (`Record.Undo`): Undo deletes the shared journal file once this process's own settings are repaid, taking a previous process's unrepaid lines with it. Needed: find the reader of game.deviation.priorJournal that companion_handshake.md describes; if one exists, run the A-killed, B-set-and-revert, C-read sequence on a test box and read C's priorJournal
  Why this class: A rare failure that destroys the only copy of a record is classed by impact in this skill; with no reader found the impact is unproven, hence unverified. RimMandrake classes rare failures as polish.

## Polish (reported once, not acted on alone)

- **invoke-async-without-cancellation** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPaintTools.cs`:61: Six files never pass cancellationToken to InvokeAsync (traps.md 3: always pass it); paint_building and cathedral_attitude_set_stage still mutate after a cancel once the queue drains.
- **inventory-unforbid-before-refusal** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPawnKitTools.cs`:713-717: inventory_transfer add clears the forbidden flag of the whole source stack before any check, so a partial move leaves the map remainder unforbidden and a refusal is not 'nothing changed'.
- **grant-ability-tracker-before-def-check** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPawnKitTools.cs`:255-263: grant_ability creates a Pawn_AbilityTracker on an animal before it checks the AbilityDef name, so a misspelt ability fails after changing the pawn.
- **paint-cells-off-map-dropped** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPaintTools.cs`:84: paint_building drops off-map cells of `cells` without a refusal or a count of them; only cellsInScope hints at it (companion design rule 1).
- **basegen-unknown-symbol-succeeds** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGenTools2.cs`:180-199 (`RunBaseGenSymbol`): run_basegen_symbol returns success for a symbol no RuleDef resolves (the Description admits it); a RuleDef.symbol check before Push would refuse it (design rule 7).
- **deviation-clean-ignores-journal** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchDeviationCore.cs`:303: Receipt's `clean` ignores priorJournal and journalCouldNotLook, so session open overlay=none admits a game with outstanding or unreadable settings debt (not handled: an unreadable journal).
- **foil-duplicate-override-restore-order** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSeedFoilTools.cs`:201-202: not handled: two overrides of one field restore in forward order and leave the first override's value; the reply does say 'an override was NOT restored'.
- **read-paths-rect-unbounded** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchHands.cs`:213-224 (`RectReads`): A [cell] rect read has no size bound in one main-thread hop, and every distinct cell path stays in JawaBenchPathCore.Parsed for the process; no caller uses rect today.
- **arm-count-patches-under-any-profile** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPatchSwitch.cs`:294-299: patch_switch arm_count adds Harmony prefixes under the CAMPAIGN profile, where alloc_probe refuses runtime patching outside TEST; the page names no profile for arm_count.

## Pedantic (2, never acted on)

- paint-dedup-comment-hedge; lock-apparel-trim-repeated

## Rejected claims

- **stages-units-assert-nothing** at `src/RimMandrake/bridgetools/TpsMathSelfTest/UnitsStages.cs`:28-48: T_StagesWorstTick and T_StagesInvalidNesting only Emit, but Utils/selftest_tps_record.py lines 867-868 assert the emitted 'stages-worst' and 'stages-invalid' lines ('assertions on production-composed lines'), so the units can fail.
