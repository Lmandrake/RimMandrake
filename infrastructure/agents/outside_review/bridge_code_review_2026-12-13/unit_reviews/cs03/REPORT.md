# Code review: unit cs03 of the RimMandrake Bridge (JawaBench companion): 13 files listed in /Users/mandrake/ClaudeWork/scratch/bridge-scan/units/cs03.txt

- Level and mode: standard, repo
- Reviewer and date: claude-opus-5.5 (bridge-scan unit agent), 2026-12-12
- Who waits: an agent driving the live game through a GABP tool call; it waits on the main-thread hop of each call (seconds budget, client timeout up to 600 s in the skill sample)
- Who waits: the game itself: every tool body runs inside ctx.MainThread.InvokeAsync, so its cost is a frame stall
- Who waits: jawa/game_comp_timing mode=run: the caller waits up to maxSeconds (default 120, max 3600) by design
- Who waits: SceneRunnerSelfTest and TpsMathSelfTest: run by selftest_scene_runner_core.py / selftest_tps_record.py on a machine with dotnet.exe
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a live map write, or a reply an agent acts on, that is wrong or reads as complete when it is not, shown by a named input traced through these lines; anything whose harm rests on engine, KCSG or SDK behaviour I could not read is an open question, and an unhandled rare fault whose effect the reply still exposes is polish.
- Polish/pedantic line: Polish has a plausible effect on how a caller reads a reply, on a later editor misled by a stale comment, or on a rare failure; an equivalent alternative, a naming or ordering choice, or a cost of a few milliseconds per manual call is pedantic.

**Verdict: 3 Problems to act on, 0 declined Problems for a decision, 1 open question, 16 polish lines (none acted on alone), 3 pedantic.**

## Coverage

- Read: all 13 unit files whole: JawaBenchMapTools.cs (2762 lines), JawaBenchKcsgTools.cs, JawaBenchGameCompTiming.cs, SceneRunnerSelfTest/Program.cs, JawaBenchDrawCensusTools.cs, JawaBenchPawnRenderTools.cs, JawaBenchShotSettleTools.cs, JawaBenchPipeTools.cs, JawaBenchShadeGridTools.cs, JawaBenchHealthTools.cs, JawaBenchReceipt.cs, TpsMathSelfTest/UnitsLifecycle.cs, JawaBenchStaticCallThingResolver.cs; skills/rimbridge-companion/SKILL.md (sections 0-5) and references/traps.md sections 3 and 5; callers and callees traced: JawaBenchNorthstarTools.cs RunningMods (JawaBenchReceipt.Build), JawaBenchTpsSampler.cs:911 (JawaBenchDrawSettle.Install), JawaBenchHealth.cs ArmNow, RM_MapComponent_ShadeGrid.cs and RM_MapComponent_PinnedSun.cs members, RM_SunHeatMath.DirectSunOffsetC, Utils/selftest_scene_runner_core.py, Utils/selftest_tps_record.py CS_UNITS, Utils/rimplace/contract.py
- Ran: grep counts, comment lines excluded: 34 `await ctx.MainThread.InvokeAsync` calls in 9 tool files, 5 pass cancellationToken; grep: TryRect callers across JawaBench.BridgeTools (10 files); grep: Python callers of jawa/connect_cells (none found in src/) and jawa/build_batch
- COULD NOT LOOK: KCSG behaviour on a rect partly off the map and whether StructureLayoutDef exposes a `Sizes` property; vendor/mod_sources on this Mac holds only SOURCES.md; read LayoutUtils.cs, GenOption.cs and StructureLayoutDef.cs in the vendored VEF tree on Archmagi; RimWorld 1.6 engine semantics of CellRect.Width/Area on an empty clipped rect, TerrainGrid.SetTempTerrain refusals and GenStuff.DefaultStuffFor; no decompiled source on this Mac; read via RimSage; RimBridgeServer.Sdk IMainThread.InvokeAsync behaviour when no CancellationToken is passed; SDK source not in the repo; read the SDK or test a cancelled call; SceneRunnerSelfTest and TpsMathSelfTest were not run: no dotnet on this Mac; run selftest_scene_runner_core.py and selftest_tps_record.py on Archmagi

## Problems

### tryrect-clips-rect-silently

- Reason and action: false-report, **return**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchMapTools.cs`:51-64 (`TryRect`)
- Promise: "rimbridge-companion SKILL.md design rule 1: 'Report refusals; never catch {}... Return cellsRequested, refusedCount and a refused[] list with a reason per item'; jawa/kcsg_place Description: "'requested' reports the rect you gave""
- Concrete case: jawa/set_terrain_layer layer=under rect='95,10,10,10' on a 100-wide map: TryRect clips to 5x10, the reply says cellsInRect:50, changed:50, refusedCount:0, success:true, so a caller diffing changed against cellsInRect sees a complete write of a 100-cell request that wrote 50. Same shape: map_zones createZone reports cellsRequested from the clipped rect, so its 'ONLY n of m' note never counts off-map cells; kcsg_place's `requested` (documented 'reports the rect you gave') reports the clipped rect; w=0 or h<0 is silently made 1. Whether a rect wholly off the map yields Area 0 or a bogus positive is COULD NOT LOOK (CellRect.Width on an inverted rect).
- Evidence: source-trace, read TryRect (MapTools 51-64) and every caller's reply in MapTools: each reports cellsInRect/cellsRequested from the clipped rect; grep shows TryRect is called from 10 files
- Why this class and action: Returned, not fixed: the helper is shared across 10 files and a refusal changes a shared tool contract.
- Smallest fix: Have TryRect refuse (return false with the map size) a rect with w<1, h<1 or any cell outside the map, as connect_cells already does for its endpoints; or keep clipping but return the requested area and add cellsOffMap to each reply.
- Cost of the change: touches several-files; revert-commit; regression risk: TryRect has callers in 10 companion files; a refusal changes behaviour for any scene that relies on clipping (e.g. a capture rect at the map edge), so each caller's prove_* script must be re-run live.

```
if (w < 1) w = 1;
if (h < 1) h = 1;
r = new CellRect(x, z, w, h).ClipInsideMap(map);
return true;
...
int wanted1 = r.Area;
if (z.Cells.Count < wanted1)
    notes.Add("ONLY " + z.Cells.Count + " of " + wanted1 + " cells were accepted - see refusedCells");
...
var requested = new { x = r.minX, z = r.minZ, w = r.Width, h = r.Height };
```

### unknown-stuff-silently-defaulted

- Reason and action: wrong-result, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchMapTools.cs`:2444-2447 (`ConnectCells`)
- Promise: "jawa/connect_cells parameter: 'Stuff for the thing, if it needs it.'; rimbridge-companion SKILL.md: 'Never guess a defName' (build_batch refuses 'No stuff ThingDef' for the same input)"
- Concrete case: jawa/connect_cells thing=Wall stuff='Granit' (a typo for BlocksGranite) mode=mine dryRun=false: the unknown name resolves to null, the default stuff is used, the wall is laid irreversibly in that stuff, and neither the dry run nor the commit reply names a stuff, so the caller never learns its stuff was ignored. jawa/build_check with the same typo tests the default stuff and reports it in `stuff`, but returns success with no warning.
- Evidence: source-trace, read connect_cells 2444-2447 and its replies 2671-2758 (no stuff field), build_check 1304-1306; compared with build_batch 934-938, which refuses an unknown stuff
- Smallest fix: In both tools, refuse a non-empty stuff that does not resolve: return Fail("No stuff ThingDef '...'", DefSuggestions<ThingDef>(stuff)) as build_batch does, and add the stuff used to connect_cells' replies.
- Cost of the change: touches file; revert-commit; regression risk: No test covers either tool's stuff path; write a live prove call with a misspelled stuff first and see it return success before the fix.

```
ThingDef sd = null;
if (!string.IsNullOrEmpty(stuff)) sd = DefDatabase<ThingDef>.GetNamedSilentFail(stuff.Trim());
if (td.MadeFromStuff && sd == null) sd = GenStuff.DefaultStuffFor(td);
...
ThingDef sd = null;
if (!string.IsNullOrEmpty(stuff)) sd = DefDatabase<ThingDef>.GetNamedSilentFail(stuff.Trim());
if (td.MadeFromStuff && sd == null) sd = GenStuff.DefaultStuffFor(td);
```

### kcsg-structure-recentred-on-clipped-rect

- Reason and action: promise-not-kept, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchKcsgTools.cs`:151-198 (`KcsgPlace`)
- Promise: "jawa/kcsg_place Description: "places a named StructureLayoutDef centred on 'rect'"; code comment 164-166: 'Re-size from the layout, centred on what the caller asked for'"
- Concrete case: layoutType=structure, a 20x20 layout, rect='240,100,20,20' on a 250-wide map: TryRect clips to x 240..249 (centre x 245), CenteredOn makes x 235..254, so the structure is centred 5 cells west of the rect given and 5 columns of it lie off the map when CleanRect and Generate run. What KCSG does with the off-map columns is COULD NOT LOOK.
- Evidence: source-trace, read KcsgPlace structure branch 151-201: TryRect clips first, CenteredOn uses the clipped rect's centre, and nothing checks the resized rect against the map before CleanRect/Generate
- Smallest fix: Parse the rect without clipping for the centre, build the layout-sized rect from it, and refuse when that rect is not wholly inside the map (name the map size).
- Cost of the change: touches function; revert-commit; regression risk: No test covers kcsg_place; a live prove call near the map edge with a known layout must be written and seen wrong first.

```
if (!TryRect(rect, map, out r, out err)) return Fail(err);
...
r = CellRect.CenteredOn(r.CenterCell, sizes.x, sizes.z);
...
getMineable.Invoke(null, new object[] { r, map });
cleanRect.Invoke(null, new object[] { layoutDef, map, r, true });
generate.Invoke(null, new object[] { layoutDef, r, map, null, false });
```


## Open questions (a measurement comes before any fix)

- **kcsg-sizes-guard-fails-open** (promise-not-kept, unverified) at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchKcsgTools.cs`:168-171 (`KcsgPlace`): The guard that the comment calls mandatory is skipped, not refused, when the size cannot be read. Needed: Read StructureLayoutDef in the vendored VEF source (Archmagi) for a public `Sizes` property and when it is set; whatever the answer, a refusal when sizes cannot be read is the one-line fix.
  Why this class: Inside RimMandrake an unproved concern is returned as polish (project-appendices.md); kept here as an open Problem because the case is stated and only the member name is unchecked.

## Polish (reported once, not acted on alone)

- **invokeasync-without-cancellation-token** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchMapTools.cs`: 29 of 34 InvokeAsync calls in this unit pass no cancellationToken (MapTools 16/16, Kcsg 3/3, GameCompTiming 6/6 incl. its finally cleanup, ShotSettle 2/2, Pipe, ShadeGrid), against traps.md 'always pass cancellationToken'.
- **gamecomp-stage-depth-stuck-after-fault** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchGameCompTiming.cs`:70-82 (`StagePre`): not handled: a throw in Core.NoteTick/StageBegin after ++StageDepth leaves __state 0, so StageFin never decrements and every later stage call reads Nested for the session; hookFaults shows it.
- **shadegrid-member-miss-throws** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchShadeGridTools.cs`:31-37,123-155 (`ReadMember`): ReadMember throws MissingMemberException out of the tool for a CreatureBehaviors build lacking SunHeatActive/IsDirectional/SunShadowDirection, where canopy/cause on the same path are reported null.
- **shadegrid-header-names-removed-heat-kind** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchShadeGridTools.cs`:3-5: The header promises 'effective heat kind', which line 124 says no longer exists (DIRECT_SUN_UNIFY_GEOMETRY_ALONE_DECIDES); a next editor reads a field that is not reported.
- **pawn-render-invoke-uncaught** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPawnRenderTools.cs`:107-114 (`PawnRenderNodes`): ParallelGetPreRenderResults is invoked with an assumed 4-argument shape and no try; a signature change throws out of the tool instead of the 'the read cannot see' refusal used beside it.
- **research-reset-ungated-no-opt-in** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchKcsgTools.cs`:360-385 (`ResearchReinventedReset`): jawa/research_reinvented_reset wipes all research of the save in one call with no confirm flag and no JAWA_GM_TOOLS gate, against design rule 4 'destructive defaults to off'; its description calls this deliberate, no owner record found.
- **research-reset-count-is-all-defs** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchKcsgTools.cs`:379-383: projectsResetCount is the count of every ResearchProjectDef, not of projects that had progress, so it reads as work done whatever the save held.
- **material-queue-refused-field-always-null** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPawnRenderTools.cs`:164-165,218: `refused` is documented 'why a set was refused' but is hard-coded null; a refusal returns Fail before it, so the field can never carry a reason.
- **designate-counters-per-cell-thing-pair** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchMapTools.cs`:1552-1570 (`DesignateBatch`): Thing designations count per (cell, thing): a 2x2 building counts alreadyPresent up to 4 times, and remove counts every unrelated thing in the rect as alreadyAbsent.
- **createzone-refusedcells-no-truncation-flag** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchMapTools.cs`:2130-2196 (`MapZones`): createZone caps refusedCells at 12 with no refusedListTruncated flag, which paintZone and the other batch writers in this file report.
- **paintarea-label-first-match** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchMapTools.cs`:2337: paintArea resolves an allowed-area label with case-blind FirstOrDefault, the ambiguity paintZone refuses (MAP_ZONES_DUPLICATE_LABEL_PICKS_ONE_1); non-destructive, so polish.
- **substructure-markdirty-note-unconditional** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchMapTools.cs`:338,357: MarkDirty is wrapped in a bare catch, yet the reply always says 'substructureGrid.MarkDirty() called', also when it threw or the grid was null.
- **temp-terrain-counted-without-readback** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchMapTools.cs`:444-445: layer=temp counts changed++ without the read-back diff that under and color use (Finding #25 fixed only under).
- **get-terrain-layers-swallow-reads-as-null** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchMapTools.cs`:210-214: Each layer read is in a bare catch, so a read that threw is reported as null, the same value as 'no such layer', and onlyFoundation drops the cell.
- **drawn-positions-sets-autosettle-before-validation** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchShotSettleTools.cs`:189-193: autoSettle on/off is applied before the lastDrawFrame lookup that can Fail, so a failed call still changes the global settle switch.
- **vef-verified-flag-on-null-reads** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPipeTools.cs`:75-90: ReadVefPipeNet stamps verified:true even when a renamed VEF member reads back null, so a shape change is reported as a verified null.

## Pedantic (3, never acted on)

- vef-manager-last-match-wins; set-fog-two-full-map-censuses; shadow-direction-read-twice
