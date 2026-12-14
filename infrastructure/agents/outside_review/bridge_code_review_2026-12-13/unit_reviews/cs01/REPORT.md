# Code review: src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs

- Level and mode: standard, repo
- Reviewer and date: claude opus 5.5 (bridge-scan unit cs01), 2026-12-12
- Who waits: an agent driving a live RimWorld over GABP waits synchronously on every call (the client example uses a 600 s timeout)
- Who waits: the game's main thread is held for the whole body of every InvokeAsync, stalling simulation and render
- Who waits: jawa/order_pawn holds its caller up to timeoutSeconds (max 300 s) wall clock while game ticks run
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a reply an agent acts on that is wrong in ordinary play (a field reported absent that exists, success for a turn that is not on screen, a clean reply over a red log line a log budget counts) or a measured main-thread stall a live game feels; a rare failure that is noticed and cheap to redo, or a cost with no measured stall, is polish, and a recorded live run of the failure would promote it.
- Polish/pedantic line: Polish could mislead the next agent reading a reply, a Description or a comment, or leaves a rare failure unhandled; a stale count, an unused local or a parser style with no effect on any reply is pedantic.

**Verdict: 2 Problems to act on, 0 declined Problems for a decision, 2 open questions, 25 polish lines (none acted on alone), 4 pedantic.**

## Coverage

- Read: src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs lines 1-7237, whole; src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWait.cs and JawaBenchWaitCore.cs (order_pawn's wait); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStageReadBack.cs (the read-back three tools here reply from); skills/rimbridge-companion/SKILL.md whole; skills/rimbridge-companion/references/traps.md section 3; skills/rimbridge/references/traps/companion.md lines 20-40; design/specs/2026-11-23-bridge-v2/polish.md (to avoid repeating its spawn_pawn line) and boundary.md lines 530-560; callers traced by grep across src/ and design/: get_terrain_batch, get_defs, set_pawn_rotation, set_pawn_xenotype, destroy_batch, set_roof_batch, spawn_batch, biome_probe, ideo_of
- Ran: grep and read-only python3 counts over the RimMandrake checkout (no build, no game, no selftest of this unit, which has no offline harness); python3 scripts/review_findings.py lint and render on this document
- COULD NOT LOOK: RimWorld 1.6 engine source (SetTerrain routing of temporary and foundation defs, casket Destroy, CurvePoint fields, Biotech natural endogenes); no decompiled assembly on this Mac; read it via RimSage on Archmagi; any live reply of the four Problems; game not launched by the brief; one quicktest call each settles them; main-thread time of set_terrain_batch read-back and set_roof_batch refresh at full-map size; no profiler run; measure with jawa tick/frame timing on a 250x250 map; RimBridge SDK behaviour when a tool task never completes (order_pawn finally); SDK source not in the checkout; skills/rimbridge/SKILL.md read only by grep for this unit's tool names, not whole

## Problems

### get-defs-names-existing-object-field-as-absent

- Reason and action: promise-not-kept, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:5245-5250, 5264-5298 (`Scalars (jawa/get_defs)`)
- Promise: "jawa/get_defs ResultDescription: "A field you ASKED FOR that does not exist on that type comes back as '(no such field)', never as null -- a typo must not be indistinguishable from a genuinely null value.""
- Concrete case: jawa/get_defs defs='ThingDef/Steel' fields='stuffProps' (deep omitted, as scenarios.py:136 calls it) returns fields.stuffProps = '(no such field)' although ThingDef.stuffProps is a public field and Steel's is non-null. The same reply comes for any named public object or struct field (genStep, race, plant, graphicData, size), so a caller reads 'this def has no such field'.
- Evidence: source-trace, traced Scalars for a NAMED public field holding a non-enumerable object with deep=false: the public loop writes nothing (5245-5250), the non-public walk uses NonPublic|DeclaredOnly so it cannot find a public field (5266-5275), and the final loop writes '(no such field)' (5296-5298). Recorded consequence: src/RimStarWars/Armoury/validation.py:371-373 ('Load 13: the old read of genStep ... gave (no such field) and FAILED a def that was wired and loaded'). Live caller today: src/RimMandrake/Utils/scenes/scenarios.py:136 asks fields=stuffProps with deep left false.
- Why this class and action: The reply text changes only for named object fields, where today's text is false; under RimMandrake's own method the finding maps to reason promise-not-kept with this page entry quoted.
- Smallest fix: In Scalars, when deep is false and the caller NAMED the field (want contains f.Name), write a labelled placeholder such as "(object <TypeName>; pass deep=true)" instead of leaving the key unwritten; an unfiltered dump keeps its old shape.
- Cost of the change: touches function; revert-commit; regression risk: No selftest harness covers Scalars (no *SelfTest project references it), so a red test needs a small harness or a live prove row first; readers that branch on the '(no such field)' text (TrophyCraft, SleepingIce) test Type-valued fields, which line 5217 already renders, so they are not affected.

```
                if (deep) outp[f.Name] = DeepSerializeValue(v, 3);
...
                            | System.Reflection.BindingFlags.DeclaredOnly;
...
            if (want != null)
                foreach (var w in want)
                    if (!outp.ContainsKey(w)) outp[w] = "(no such field)";
```

### set-pawn-rotation-laying-pawn-reports-turned

- Reason and action: promise-not-kept, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:2851-2852, 2903-2918, 2943 (`SetPawnRotation (jawa/set_pawn_rotation)`)
- Promise: "jawa/set_pawn_rotation ResultDescription: "success is false unless every pawn actually reads back the rotation asked for, so a locked or laying pawn cannot report a turn that did not happen.""
- Concrete case: set_pawn_rotation pawnId=<a colonist asleep in bed or downed> dir=east returns success:true, turned:1, with visible:false on the row; the screen keeps the LayingFacing() view. Callers that act on success alone and then photograph: walk_station1_fix.py (Pyrelands visit 4), face_east in walk_new_stations.py, stage_xenotype_grid.py:371.
- Evidence: source-trace, read the ResultDescription (2851-2852) against the code: for a laying or downed pawn the code's own comment (2897-2902) says 'the field takes the value and the screen never changes', set_Rotation guards only debugRotLocked (2906-2909, cleared at 2910), so after == want, ok is true (2918) and success is true (2943). visible:false and a message warning are reported, but success is not false. Engine behaviour taken from the file's comments, not from the assembly.
- Why this class and action: The promise is in the tool's outward ResultDescription, whose readers are the agents calling it, so it counts though no reader is in this unit.
- Smallest fix: Make the per-pawn ok require visible when not unlocking (ok = unlock || (after.AsInt == want.AsInt && visible)); or, if a turned-but-hidden pawn should pass, correct the ResultDescription sentence to say laying pawns read back the turn and report visible:false.
- Cost of the change: touches lines; revert-commit; regression risk: No offline test covers this tool; the fix needs a live prove row with one sleeping pawn first. A caller that turns sleeping pawns on purpose would start to see success:false, which is the promised reply.

```
                    var visible = posture == PawnPosture.Standing || pawn.Crawling;
...
                        pawn.Rotation = want;
...
                    var ok = unlock || after.AsInt == want.AsInt;
...
                    success = rows.Count > 0 && applied == rows.Count,
```


## Open questions (a measurement comes before any fix)

- **spawn-batch-stuffless-op-logs-red-error** (false-report, unverified) at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:648-650, 789 (`SpawnBatch (jawa/spawn_batch)`): An op for a stuffed def with no stuff writes a red error into the game log and places a substituted material while the reply reads clean. Needed: On a quicktest map run jawa/spawn_batch ops='Wall:10,20', then jawa/drain_log errorsOnly=true contains='MakeThing'; and check whether the Traces run's log budget counted that line.
  Why this class: Not yet run live; under RimMandrake's method an unproved concern is returned as polish naming this measurement. The smallest fix once proved: pass GenStuff.DefaultStuffFor(def) when stuff is omitted and the def is MadeFromStuff, and report the stuff used per def.
- **get-defs-list-cap-cuts-silently** (promise-not-kept, unverified) at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:5167, 5240 (`Scalars / DeepSerializeValue (jawa/get_defs)`): A list field is cut at 64 items with nothing in the reply saying so, which is a half-serialised value read as whole. Needed: Count ThingDef Human's recipes on the owner's full mod list (jawa/get_defs ThingDef/Human fields=recipes against the def dump, or a live count via jawa/static_call) and see whether it exceeds 64.
  Why this class: The 64 cap itself is deliberate (comment at 5137); the finding is the missing truncation marker. Under RimMandrake's method this returns as polish naming the count still owed.

## Polish (reported once, not acted on alone)

- **destroy-batch-pawn-guard-covers-spawned-pawns-only** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:1021-1034 (`DestroyBatch`): 'PAWNS ARE NEVER DESTROYED ... whatever the filter says' guards only spawned Pawn things in the cell list: a corpse (category Item) and a building holding a pawn (casket, vat, pod) are destroyed with what they hold.
- **terrain-capture-top-reads-overlay** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:518, 1120-1123 (`GetTerrainBatch / ReadLayer`): A top-layer capture reads TerrainAt, which returns the temp or foundation overlay (comment 340-344), so replaying it paints floodwater or Substructure into the top grid: 'restore it exactly' fails on flooded or substructured cells.
- **terrain-capture-skips-null-cells** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:519-523 (`GetTerrainBatch`): An under or foundation capture omits cells with no terrain in that grid, so replaying it cannot remove what a later paint added there; no caller captures those layers.
- **order-pawn-restore-hangs-when-frames-stop** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:3525-3534 (`OrderPawn finally`): not handled: the speed restore in the finally calls InvokeAsync with no token, which never completes while frames are stopped, against the traps.md section 3 rule; the comment records the choice as deliberate.
- **invoke-async-without-token** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:5387-5490, 7214-7215 (`ListFactions, WorldNeighbors`): jawa/list_factions and jawa/world_neighbors' ticksGame read call InvokeAsync without the cancellationToken that companion SKILL section 2 requires on every call; both bodies are cheap reads.
- **tile-dumps-overwrite-in-place** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:4078-4087, 7181-7202 (`WorldTileExport, WorldNeighbors`): not handled: a cancelled or failed write leaves a truncated CSV in place of the previous export at the default path readers use; write to a temp file and rename. A rerun regenerates it.
- **world-neighbors-self-check-assumes-full-planet** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:3095-3097 (`WorldNeighbors description`): 'exactly 12 tiles with 5 neighbours and the rest with 6' holds for a whole sphere; at partial planetCoverage edge tiles may have fewer, so the self-check would read as a broken dump.
- **ideo-world-pawns-counted-as-npc** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:5945-5953, 6034-6036 (`IdeoOf`): worldPawns counts dead and player-faction world pawns (caravan members live in WorldPawns), yet nonPlayerBelieversTotal adds them as non-player believers; otherOnMap, the deciding number, is unaffected.
- **set-plants-success-comment-contradicts-code** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:1536-1538 (`SetPlants`): The comment says a call that planted nothing is not a success, but success is true when only clearing happened (density skipped every cell); the next editor is misled.
- **set-roof-batch-refresh-rebuilds-terrain** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:4767-4771, 5076-5092 (`SetRoofBatch / RefreshRect`): refresh dirties the TERRAIN mesh over every op rect though SetRoof self-dirties roofs (5063-5075): refresh=true rebuilds terrain for nothing, refresh=false stops no redraw. Frame cost not measured.
- **set-roof-batch-unnamed-op-removes-roof** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:4676 (`SetRoofBatch`): An op with no roof name and no roofDef REMOVES the roof (default 'None'), which neither parameter says; companion design rule 4 asks destructive defaults to be off. Every current caller names a roof.
- **get-defs-limit-drops-pairs-silently** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:4202, 4300 (`GetDefs`): Pairs past `limit` (default 200) are dropped with no count, and `requested` reports the truncated number; most callers chunk below it.
- **deep-serialize-property-structs-read-empty** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:5174-5182 (`DeepSerializeValue`): deep=true renders a value whose data lives in properties (a Dictionary's KeyValuePair; CurvePoint, if its fields are private) as {}, the 'real, present, empty' shape lines 5145-5153 call a defect; no caller asks for one.
- **comp-scalars-swallows-throw-and-null** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:5306-5310 (`CompScalars (jawa/get_def)`): CompScalars still uses catch{continue} and drops nulls, so a comp field that threw and a null field both vanish; finding #31 fixed this only in Scalars.
- **get-def-duplicate-stat-throws** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:1847-1849 (`GetDef`): not handled: statBases.ToDictionary throws on a def that lists one stat twice (a config error modded lists produce), and the whole call fails with a bare exception.
- **xenotype-stale-flag-may-fire-on-natural-genes** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:3075, 3096-3099 (`SetPawnXenotype`): staleEndogenes is endogenes>0 after converting to a non-inheritable xenotype; natural skin and hair endogenes would set it and the note blames an earlier xenotype. No reader uses the flag.
- **set-pawn-style-haircolor-always-ok** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:2551-2554, 2735 (`SetPawnStyle`): The ResultDescription promises every requested field reads back, but hairColor always reports ok:true by design (2725-2728); say so in the ResultDescription.
- **clear-ui-all-description-omits-world-loss** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:5545-5550 (`ClearUi`): The `all` description names dismissed dialogs but not the recorded loss of a painted world at the landing page (rimworld-world-editing SKILL.md:247); companion design rule 3 puts the trap in the Description.
- **stage-read-back-allocates-per-cell** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:286, 358, 399 (`SetTerrainBatch`): The read-back keeps one Row (a List and a SortedDictionary) per in-bounds cell and sorts every line for its digest inside the main-thread hop, up to 70,000 rows. COULD NOT LOOK: hop time at 62,500 cells.
- **refresh-rect-comment-says-border** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:5082-5092 (`RefreshRect`): The comment says the loop walks the border cells; it walks every cell of the rect.
- **biome-probe-commonality-ignores-coastal-and-pollution** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:6191-6195, 6694-6710 (`BiomeProbe / DeclaredBiomeEntries`): commonality is CommonalityOfAnimal only, so an animal declared only in the coastal or pollution list reads spawning at commonality 0, and an animal in two lists keeps the last list's declared weight.
- **send-letter-no-read-back** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:4617-4634 (`SendLetter`): success is true without reading the letter stack back, so a letter a patch suppressed reads as sent (GM build only).
- **hostile-key-means-two-things** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:2338, 1184-1188 (`SpawnPawn / ListPawns`): spawn_pawn's row `hostile` is faction-only while list_pawns' `hostile` is now pawn.HostileTo(player), so one key means two things across the pair.
- **damage-skips-all-player-faction** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:1715-1719, 1769 (`Damage`): allowColonists=false skips every player-faction pawn (animals, mechs) while the parameter and message say colonists.
- **spawn-batch-per-def-top-12** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:908-909 (`SpawnBatch`): perDef keeps the 12 largest defs with no marker, so a 13th def reads as absent in a reply described as per-def totals.

## Pedantic (4, never acted on)

- wantunder-unused-local; stale-column-and-line-counts; roof-null-token-undocumented; inspect-string-own-rect-grammar

## Rejected claims

- **spawn-pawn-fails-mid-batch** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs`:2216-2221 (`SpawnPawn`): Only iteration 0 can be off-map: later cells come from TryFindRandomCellNear on the map, or fall back to the root cell already checked at i=0, so nothing has spawned when the Fail returns.

## Notes beside the rendered report

- How the thresholds were set. Every caller of this file is an agent driving a live game, and that agent acts on `success` and on the named reply fields. So a reply that is wrong in ordinary play is the Problem line. Cost findings stay polish until a stall is measured: no profiler reading exists for any hop in this unit, and three of the batch tools already cap cells before the main-thread hop.
- RimMandrake mapping. Under `src/RimMandrake/rimflow/roles/code_review.md`, the two open questions (`spawn-batch-stuffless-op-logs-red-error`, `get-defs-list-cap-cuts-silently`) go back as polish, each naming the measurement it still needs. They are kept here as `unverified`/`measure` so the measurement is not lost.
- Token lens: not applicable. The unit makes no model call.
- No outcome ledger was written, because no finding has been settled.

## Summary

- Counts: 2 verified Problems (both `fix`, each one function), 2 unverified Problems (`measure`), 25 polish, 4 pedantic, 1 rejected.
- Top Problem: `get-defs-names-existing-object-field-as-absent`. `jawa/get_defs` answers `'(no such field)'` for a named public field that holds an object, such as `stuffProps`, `genStep` or `race`. That is the exact marker the tool promises to use only for a field that does not exist. It has already failed a correct def once (Armoury load 13).
- Token lens: not applicable (no model call).

## Skill friction

- `references/project-appendices.md` names "`CODE_REVIEW_STANDARD.md` at the repo root" as RimMandrake's measure. No such file exists in `~/dev/RimMandrake` (searched to depth 3). The method file `src/RimMandrake/rimflow/roles/code_review.md` does exist. I did not fix this, because done = report and the skill belongs to another repo.
- Lint's 240-character, one-line limit on polish lines forced evidence (caller paths, engine anchors) out of some polish lines. It also could not hold a COULD NOT LOOK note inside a polish line. I moved those notes to `needed_measurement` and to the coverage section.
- The generic skill keeps an unproved Problem as `unverified`/`measure`, and the RimMandrake appendix says to return it as polish. Lint accepts only the first form, so a review done the RimMandrake way cannot pass lint. I used the generic form and noted the mapping.
- Mode `repo` for a unit that is one file has no distinct meaning in the skill's references. It reads the same as `file` here.
