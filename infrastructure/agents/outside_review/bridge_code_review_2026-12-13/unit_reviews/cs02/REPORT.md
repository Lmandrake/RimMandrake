# Unit cs02 review (Bridge scan, 2026-12-12)

Summary:
- Counts: 1 Problem (verified, action fix), 0 declined, 0 open questions, 18 polish, 2 pedantic, 1 rejected claim.
- Top Problem: `mutator-histogram-capped-at-sixty`. `jawa/world_mutators_audit` promises "histogram of every mutator" and returns only the top 60. The Ash'karr record holds 88 distinct mutators, so 28 are dropped and nothing in the reply says the list was cut.
- Token lens: not applicable. The unit makes no model call.

Thresholds and their reasoning are in the header below. In short, the bar for a Problem is a wrong answer that a named reader acts on, with RimMandrake's appendix applied: a rare or unproved case goes to polish. That appendix rule decided most of this unit. The world tools were already hardened by two earlier reviews (2026-09-09 and 2026-10-20), and what is left is mostly success flags that merge two answers, in replies no pipeline found here branches on.

Skill friction: the skill's significance gate (step 5) keeps a rare failure with real impact as a Problem, while the RimMandrake appendix forces every rare or unproved case to polish. The skill states that conflict but leaves the reviewer to apply it to every finding. Here it moved `invoke-async-without-cancellation-token` (29 of 35 calls, which breaks the project's traps.md rule, with harm unknown because there is no SDK source) and `objects-remove-no-map-guard` from Problem to polish. A reader who disagrees should argue the appendix rule, not those two findings. The lint's one-line limit (240 characters) also forced the evidence for several polish lines to be terse.

Files: `/Users/mandrake/ClaudeWork/scratch/bridge-scan/out/cs02/findings.json` (lint PASS, `lint.txt`). The rendered report follows. There is no review-records folder for this target, so no outcome ledger was written.

---

# Code review: unit cs02: bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs, JawaBenchFlightCore.cs, DrawOrderSelfTest/Program.cs, StallProbeSelfTest/Stubs.cs (RimMandrake)

- Level and mode: standard, repo
- Reviewer and date: claude-opus-5.5 (bridge-scan subagent), 2026-12-12
- Who waits: agents driving a live RimWorld through rimbridge_client: every world tool runs its whole body inside ctx.MainThread.InvokeAsync, so the game frame waits for it
- Who waits: Utils pipelines w9_run.py, remake/repaint_stamp.py, first_light.py, reload_check.py: branch on success, matchPct, checkedRows, offenderCount
- Who waits: scenes/scenelib.py: world_objects_get/set/remove and world_tile_set during scene setup and teardown
- Who waits: selftest_order_wait.py, selftest_draw_order.py, selftest_stall_probe.py: compile FlightCore, DrawOrderSelfTest and the StallProbe stubs offline
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a wrong or missing answer that a named reader acts on in ordinary operation (a Utils pipeline such as w9_run, or the tool Description a driving agent reads), on input the Ash'karr record or live world really holds; per RimMandrake's appendix a rare failure or an unproved case is polish naming its missing evidence, and a main-thread cost is polish until a recurring caller and a size are shown.
- Polish/pedantic line: Polish has a plausible effect on how a caller reads a tool reply (a merged success flag, a miscounted field, a capped list that reads as complete) or on the next editor; a choice with no effect on any reply or reader (case of one literal, a whitespace-only cell nothing emits) is pedantic.

**Verdict: 1 Problem to act on, 0 declined Problems for a decision, 0 open questions, 18 polish lines (none acted on alone), 2 pedantic.**

## Coverage

- Read: src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs (all 5,191 lines); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlightCore.cs (all 24 lines); src/RimMandrake/bridgetools/DrawOrderSelfTest/Program.cs (all 100 lines) and DrawOrderSelfTest.csproj; src/RimMandrake/bridgetools/StallProbeSelfTest/Stubs.cs (all 91 lines) and StallProbeSelfTest.csproj; skills/rimbridge-companion/SKILL.md, references/traps.md, skills/rimbridge/references/world-authoring.md; callers traced: Utils/w9_run.py stages 3 and 5, remake/repaint_stamp.py, first_light.py, reload_check.py, scenes/scenelib.py, selftest_order_wait.py, selftest_draw_order.py, JawaBenchFlightTools.cs use of FlightCore; design/specs/2026-11-24-bridge-order-waits/boundary.md entry flight-maintain-holds-started
- Ran: grep counts: InvokeAsync call sites (35) and those passing cancellationToken (6) in JawaBenchWorldTools.cs; python3 -I over world/ASHKARR_*_mutators.csv: 88 distinct mutator defNames in each record; python3 -I over world/ASHKARR_*_settlements.csv: no duplicate tile, no world_object_def column; reference searches for mutatorHistogram, world_links_set, world_links_validate, world_tile_validate callers under src, design, skills
- COULD NOT LOOK: what RimBridgeServer.Sdk InvokeAsync does with a cancelled token or with none; no SDK source on this Mac; read the SDK or cancel a queued call against a paused game; every live tool reply; done=report and no game here; run each tool on a world load; main-thread wall time of texture_audit, world_lint and world_links_validate per call; no run record read; time each call on the full mod list; the three offline selftests; no dotnet on this Mac; run them on Archmagi; the RimWorld 1.6 values of Pawn_FlightTracker.FlightState; no game source here; read the enum or log FlightStateRaw on a live takeoff

## Problems

### mutator-histogram-capped-at-sixty

- Reason and action: promise-not-kept, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`:2054-2061, 2109-2111 (`WorldMutatorsAudit`)
- Promise: "jawa/world_mutators_audit ResultDescription: "histogram of every mutator by count"; parameter: "Also return the full mutator histogram""
- Concrete case: On a planet carrying the Ash'karr record's 88 distinct mutators, the reply holds the 60 most common; the other 28 defNames are absent, with no field saying the list was cut, so a reader asking whether a rare mutator is on the planet reads absence as zero.
- Evidence: source-count, read lines 2047-2061 and 2109-2111; counted 88 distinct mutator defNames in world/ASHKARR_WORLDMAP_mutators.csv (6,710 rows), the record the live planet is stamped from
- Why this class and action: No program consumer was found; the reader is the driving agent named by the tool's own Description, which the 2026-12-12 ruling counts as a reader for a promise stated to outside callers.
- Smallest fix: drop `.Take(60)` (88 entries is a small reply), or keep the cap and add `histogramDistinct = hist.Count` and `histogramTruncated = hist.Count > 60`
- Cost of the change: touches lines; revert-commit; regression risk: no offline test covers this tool; no Python caller reads mutatorHistogram (searched src, design, skills), so the change reaches only agents reading the reply; check live once on a world load

```
ResultDescription = "success, histogram of every mutator by count, and offenders[].")]
...
[ToolParameter(Description = "Also return the full mutator histogram. Default true.")] bool histogram = true)
...
mutatorHistogram = histogram
    ? hist.OrderByDescending(k => k.Value).Take(60).ToDictionary(k => k.Key, k => k.Value)
    : null,
```


## Polish (reported once, not acted on alone)

- **invoke-async-without-cancellation-token** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs` (`29 of 35 ctx.MainThread.InvokeAsync calls, e.g. lines 71, 282, 729, 1418, 2466, 5136`): 29 of 35 InvokeAsync calls pass no cancellationToken, against traps.md section 3 (always pass it); what a cancelled call then does (still writes later, never returns) is unknown without the SDK. (classed: A project rule broken at a counted size, with the harm unproved; RimMandrake returns an unproved concern as polish.)
- **coast-read-false-on-throw** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`:1838-1842 (`SafeIsCoastal`): not handled: SafeIsCoastal returns false on any throw, so audit and lint count that tile's Coast as stale, and w9_run stage 3 then removes Coast from it; no throw of CoastDirectionAt has been seen.
- **links-set-success-on-partial-path** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`:1250 (`WorldLinksSet`): success = laid > 0, so a path with one non-adjacent or outranked pair still reads success (the pair is only in refused[]); world_links_import fails on any refused row. No program caller found.
- **links-validate-success-on-unread-csv** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`:1717-1722, 1737, 1767, 1777 (`WorldLinksValidate`): A missing or headerless `path` still returns success:true with csv.error; csv.matchPct counts malformed rows in its denominator; a kind other than 'river' (a typo) is compared as a road.
- **settlements-dry-run-green-where-apply-refuses** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`:4607-4625 (`WorldSettlementsImport`): Dry run answers success:true with wouldSkipOccupied>0 or duplicateTiles, where apply+clearExisting refuses on those numbers; w9_run gates stage 5 on success. The record CSVs hold no duplicate tile (measured).
- **texture-audit-cap-reads-clean** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`:4321, 4368, 4419-4430 (`TextureAudit`): With maxPaths set the sweep stops early, yet the message still reads 'No dead texPaths in N path(s)' and `truncated` covers only the row limit, so a partial sweep reads as a clean one.
- **world-view-north-up-swallowed** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`:569-572, 592 (`WorldView`): `try { cam.RotateSoNorthIsUp(false); } catch { }` then echoes northUp from the request, so a failed rotation reads as done; the companion skill's rule 1 forbids catch {}.
- **objects-validate-tests-type-not-def** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`:2585-2611, 3215 (`WorldObjectsValidate, WorldLint`): Validate and lint test `is Settlement`, so world_object_def rows (Inhabited_Settlement, not a Settlement type) escape the null-faction, on-water and stacked checks; no record CSV uses that column today (measured).
- **objects-remove-no-map-guard** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`:3391-3395 (`WorldObjectsRemove`): not handled: Destroy() runs on a MapParent whose map is still attached, which lines 4634-4643 say orphans the map; scenelib.drop_map removes every tile object even after map_drop failed.
- **objects-add-drops-name-for-other-defs** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`:3344-3345 (`WorldObjectsAdd`): world_objects_add sets a name only on a Settlement, so a name for another def is dropped under success:true; world_settlements_import uses SetGenericWorldObjectName for that case.
- **mutator-conflict-count-unit** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`:1995-2001, 2035-2038 (`WorldMutatorsSet`): unresolvedCategoryConflicts counts (requested def, prior mutator) pairs, several per tile, while the reply's own note says it counts tiles.
- **csv-errors-cite-data-row-not-line** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`:759, 949 (`WorldTileImport, WorldTileValidate`): Import and validate errors say 'Row N' with N the data-row counter, not the file line; TileCsv.LineNos (612-614) exists for this and settlements_import uses it, so a reader opens the wrong line.
- **tile-import-dry-run-omits-clamps** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`:799-811, 825-853 (`WorldTileImport`): The dry run counts badCells but never clampedCells, so it cannot predict the out-of-range clamps the apply then reports.
- **read-tile-csv2-is-pass-through** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`:1381-1392 (`ReadTileCsv2`): ReadTileCsv2 only forwards to ReadTileCsv, which already takes requireTileColumn; its comment says the wrapper exists for that flag, which misleads the next editor about which reader to call.
- **hilliness-zero-is-undefined** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`:183-196, 261, 275 (`TryHilliness`): world_tile_set documents five names 'or 0-5'; 0 is Hilliness.Undefined (RM_LakeFloorMath.cs:102), so a caller counting Flat as 0 shifts every tile one band; today's producers emit names or 1-5.
- **relations-get-reads-first-of-def** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`:3502-3505, 3627-3636 (`FactionRelationsGet`): A read naming a defName that matches several live factions returns the first one's cell with no note, while the write path refuses the same name as ambiguous.
- **tile-validate-unchecked-reads-zero-percent** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`:1022, 1031 (`WorldTileValidate`): With every row skipped, success stays true and matchPct reads 0.0, so first_light.py reports 'tiles 0.0% match' for a CSV it could not compare at all.
- **flight-state-constants-unchecked** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlightCore.cs`:9-13: The four FlightState values are 'read from source'; selftest_order_wait compiles against these same constants, so a wrong value passes it, and no live read of the enum was found.

## Pedantic (2, never acted on)

- links-clear-kind-both-case; whitespace-cell-reads-present

## Rejected claims

- **feature-ctor-leaves-id-zero** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`:2796, 4973: indirect but sufficient: infrastructure/state/items/closed/WORLDVIEW_MISLABEL_FALLOUT_1.md measured distinct uniqueIDs 21..92 over the 71 regions of the Ash'karr save, whose regions this tool imports through the same constructor, so the constructor assigns ids
