# Code review: RimMandrake Bridge unit cs07 (16 files: JawaBenchSocietyTools, StatTools, CalmProfile, CalmProfileCore, NullTextureProbe, PenTools, FlowWorksPlaytestHose, TypeInspect, MiscTools2, ProjectileTools, StaticCallArgsCore, TextureExportTools; WorldTapsSelfTest, WorldArgsSelfTest, TpsMathSelfTest/UnitsSettings.cs, TestHooksSelfTest FakeCompanion)

- Level and mode: standard, repo
- Reviewer and date: Claude Opus 5.5 (subagent, bridge-scan unit cs07), 2026-12-12
- Who waits: an agent driving the live game over GABP: every [Tool] body runs inside ctx.MainThread.InvokeAsync, so the game's frame waits for it and the agent's client waits 30-600 s (rimbridge_client timeouts)
- Who waits: the game itself every frame: JawaBenchCalmProfile.Frame (FramePre on Root_Play.Update) and the null-texture Harmony prefix on every GUI.DrawTexture call
- Who waits: the game on every pawn spawn on the calm profile's map (JawaBenchCalmProfile.Spawned walks a StackTrace)
- Who waits: Python drivers of the C# selftests (selftest_world_args_core.py, the TpsMathSelfTest and WorldTaps drivers), run by hand or by run_selftests
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a wrong, false or refused answer to an ordinary documented request that an agent driving the live game acts on or cannot get around, a read the client refuses in ordinary operation, a main-thread stall a waiter can notice, or provably dead code; a rare failure (a throwing engine call, a second failure) is polish by RimMandrake's own method, and a cost needs a recurring caller and a size; a recorded case of the input occurring, or a caller in the repo, would move a polish line up.
- Polish/pedantic line: Polish is anything a later caller or editor could plausibly be misled by or a run plausibly harmed by (an unreported partial write, an unenforced project rule, a field that reads as more than it is); pedantic is a naming or shape choice whose meaning is plain where it is used.

**Verdict: 4 Problems to act on, 0 declined Problems for a decision, 0 open questions, 20 polish lines (none acted on alone), 3 pedantic.**

## Coverage

- Read: src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSocietyTools.cs (1456 lines, whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStatTools.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalmProfile.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalmProfileCore.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchNullTextureProbe.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPenTools.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksPlaytestHose.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTypeInspect.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchMiscTools2.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchProjectileTools.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStaticCallArgsCore.cs (whole); src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTextureExportTools.cs (whole); src/RimMandrake/bridgetools/WorldTapsSelfTest/Program.cs (whole); src/RimMandrake/bridgetools/WorldArgsSelfTest/Program.cs (whole); src/RimMandrake/bridgetools/TpsMathSelfTest/UnitsSettings.cs (whole); src/RimMandrake/bridgetools/TestHooksSelfTest/Fixtures/FakeCompanion/FakeCompanion.cs (whole); callers and callees traced outside the unit: JawaBenchMapTools.RunMapFinalizeSteps, JawaBenchGates.cs (Arm, HoldQueue, GiveBackQueue), JawaBenchGatesCore.cs (Gate, QueueHold), JawaBenchSafetyCore.cs (CampaignDenied, QuietBlock), JawaBenchAwareness.WildHolds, JawaBenchTapFixtureTools (jawa/scene_gate), Utils/rimbridge_client.py (READ_ONLY_TOOLS, looks_read_only, call), Utils/scene.py _read_only, Utils/selftest_world_args_core.py, design/specs/2026-11-23-bridge-v2/boundary.md CALM PROFILE and polish.md, skills/rimbridge-companion/SKILL.md and references/traps.md, rimflow/roles/code_review.md, the closed item TILEGEN_SILENT_REUSE_1
- Ran: python3: rimbridge_client.RimBridge.looks_read_only on 8 tool names (read-only, no connection): pawn_stats, thing_stats, room_get, projectile_damage, startup_types, nulltex_probe, calm_profile -> False; pawn_get -> True; python3: parsed the recorded observed/2026-08-21/B54_faction_faiths/ideo_of_world1.json: 45 ideos, 4 carry both Funeral and AM_FuneralNoCorpse; grep reference searches across the whole RimMandrake repo (.cs, .py, .md, .json) for the dead members named below
- COULD NOT LOOK: the C# selftests (WorldTapsSelfTest, WorldArgsSelfTest, TpsMathSelfTest, CalmProfileSelfTest); no dotnet on this Mac and the drivers need dotnet.exe on Archmagi; run their Python drivers on Archmagi; what RimBridgeServer.Sdk's MainThread.InvokeAsync does when no CancellationToken is passed and frames stop, and whether the bridge cancels the token on a client timeout; closed SDK not read here; a live call with frames stopped, or the SDK decompile; every RimWorld 1.6 engine claim in the code comments (AddObligation no-op shapes, AdjustSeverity, SetIcon, GetOrGenerateMap); no 1.6 source or decompile on this machine; rimsage on the machine that has it; main-thread cost of jawa/thing_stats (thing= indexes every thing on every map) and jawa/pawn_stats (ShouldShowFor twice per StatDef); no live game; time one call on a full-list game

## Problems

### read-tools-refused-as-mutations

- Reason and action: duplicate-decider, **return**
- Where: `src/RimMandrake/Utils/rimbridge_client.py`:839-856 (`READ_ONLY_TOOLS`)
- Concrete case: jawa/startup_types: scene.py's decider says read-only (its Description starts 'READ ONLY.'), the client says mutating (measured False). jawa/pawn_stats, thing_stats and room_get are pure reads with live callers (Stillsand/validation.py:1714 and 2518, Warcasket/validation.py:129 and 311, HugeThings/validation.py:579, Graffiti/validation.py:1252) and the client judges every one of them a mutation, so after any earlier call ends with an UNKNOWN outcome (the recorded testq case in the comment above READ_ONLY_TOOLS) or while another driver holds the bridge, the read is refused and the row reads UNMEASURED; `rimbridge_client.py --call jawa/pawn_stats` refuses with exit 3 without --yes-i-know-this-is-live
- Evidence: runtime-measurement, ran rimbridge_client.RimBridge.looks_read_only: False for jawa/startup_types, pawn_stats, thing_stats, room_get, projectile_damage; read Utils/scene.py:1157-1161, which calls a tool read-only when its C# Description begins READ ONLY (startup_types and texture_export do); traced RimBridge.call lines 1532-1580: a call judged mutating is refused on a driver crossing, an earlier INDETERMINATE marker, or a short deadline
- Why this class and action: the fix lives outside the unit, in the client every live caller shares, so the action is return, not fix
- Smallest fix: add jawa/pawn_stats, jawa/thing_stats, jawa/room_get, jawa/projectile_damage and jawa/startup_types to READ_ONLY_TOOLS (texture_export writes a file: the owner decides); better, have looks_read_only read the live descriptor's READ ONLY declaration as scene.py does, so one decider remains
- Cost of the change: touches shared-interface; revert-commit; regression risk: selftest_bridge_evidence.py checks looks_read_only on named reads and mutations; it can fail, and would need the new names

```
READ_ONLY_PREFIXES = ("list_", "get_", "search_", "find_", "compile_", "ping")
...
READ_ONLY_TOOLS = ("jawa/companion_handshake", "jawa/running_mods", "jawa/map_info", "jawa/thing_graphic",
                   "jawa/thing_explain", "jawa/texture_memory", "jawa/pawn_get", "jawa/flowworks_excavation_report",
                   "jawa/flowworks_excavation_rect")
...
"jawa/startup_types",
            Description =
                "READ ONLY. Lists every type carrying [StaticConstructorOnStartup] ...
```

### exact-ritual-name-refused-as-ambiguous

- Reason and action: promise-not-kept, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSocietyTools.cs`:375-385 (`IdeoRitualObligation`)
- Promise: "ToolParameter 'ritual': "PreceptDef defName or label substring matching a Precept_Ritual already on this ideo." and the Description: "make the colony owe a named ritual on a named ideo""
- Concrete case: jawa/ideo_ritual_obligation ideo='Prime Legion' ritual='Funeral': the exact defName Funeral matches, AM_FuneralNoCorpse matches as a substring and its label 'funeral (no corpse)' matches too, so the tool refuses 'matches 2 ritual precepts ambiguously'. No spelling reaches Funeral alone (the label 'funeral' is also a substring of the other label), so on 4 of the 45 recorded ideos the vanilla funeral can never be obligated, and jawa/ideo_precept_edit action=remove precept=Funeral refuses the same way
- Evidence: source-trace, read the match at JawaBenchSocietyTools.cs:375-385 (and the same shape at 297-307); parsed the recorded ideo_of_world1.json: Prime Legion, Bloody Way, the Contract and Outlaw University each carry rituals Funeral (label 'funeral') and AM_FuneralNoCorpse (label 'funeral (no corpse)')
- Why this class and action: the refusal is loud, but the input is inside ACCEPTS (a defName), occurs in a recorded world, and has no workaround, so it is a kept-promise failure, not a rare input
- Smallest fix: in both matchers, return the single exact defName match when one exists, and fall back to the substring set only when none does
- Cost of the change: touches file; revert-commit; regression risk: no test covers these matchers; a test first: a fake ideo with Funeral and AM_FuneralNoCorpse, ritual='Funeral' must resolve to Funeral

```
var matches = (target.PreceptsListForReading ?? new List<Precept>()).OfType<Precept_Ritual>().Where(r => r != null && (
    string.Equals(r.def != null ? r.def.defName : null, wanted, StringComparison.OrdinalIgnoreCase)
    || (r.def != null && r.def.defName != null && r.def.defName.IndexOf(wanted, StringComparison.OrdinalIgnoreCase) >= 0)
    || (r.Label ?? "").IndexOf(wanted, StringComparison.OrdinalIgnoreCase) >= 0)).ToList();
...
if (matches.Count > 1)
    return Fail("'" + wanted + "' matches " + matches.Count + " ritual precepts ambiguously.",
...
var matches = (target.PreceptsListForReading ?? new List<Precept>()).Where(p => p != null && (
    string.Equals(p.def != null ? p.def.defName : null, wanted, StringComparison.OrdinalIgnoreCase)
    || (p.def != null && p.def.defName != null && p.def.defName.IndexOf(wanted, StringComparison.OrdinalIgnoreCase) >= 0)
```

### calm-breaches-dead-members

- Reason and action: dead, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalmProfileCore.cs`:30-33, 215, 233, 237, 241 (`ControlDef.Reach, Breaches.OfKind, Breaches.Clear, Breaches.SinkFaults`)
- Concrete case: complete reference search, scope the whole RimMandrake checkout: OfKind has 1 hit (its definition), Breaches.Clear has 0 callers (the only Breaches.Clear() in the tree is JawaBenchCalm.cs:325 on the other C.BreachLog type), ControlDef.Reach is assigned once (ClearSite's 'save') and read nowhere; Entry.Reach, the field Reply reports, is a different field filled literally at JawaBenchCalmProfile.cs:262. SinkFaults is counted and never surfaced, so a breach row that failed to reach the run trace leaves no reading anywhere
- Evidence: source-count, grep over the whole RimMandrake repo (.cs, .py, .md, .json; obj and bin excluded) for OfKind(, B.Clear(, .Reach, SinkFaults and their quoted names: no reader of Breaches.OfKind, Breaches.Clear or ControlDef.Reach anywhere, including CalmProfileSelfTest/Program.cs and selftest_calm_profile.py; SinkFaults is written at line 233 and read nowhere (Reply does not include it)
- Smallest fix: delete OfKind, Clear and ControlDef.Reach (and the constructor argument); either delete SinkFaults or add it, with a count of EmitTap returning -1, to Reply's breaches block
- Cost of the change: touches file; revert-commit; regression risk: CalmProfileSelfTest compiles this file and would fail to build if anything still named a deleted member; it can fail

```
internal string Name, Class, Counts, CertLine, Reach;
...
{ Name = name; Class = cls; Counts = counts; CertLine = certLine; Destructive = destructive; Reach = reach; }
...
internal long OfKind(string kind) { lock (_gate) { long n; _byKind.TryGetValue(kind, out n); return n; } }
...
internal void Clear() { lock (_gate) { _rows.Clear(); _byClass.Clear(); _byKind.Clear(); _dropped = 0; } }
...
catch { SinkFaults++; }
```

### pen-stash-tick-never-read

- Reason and action: dead, **fix**
- Where: `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchPenTools.cs`:37, 174 (`PenStash.releasedTick`)
- Concrete case: complete reference search, scope the whole checkout: one declaration and one write, no read, and the stash is never serialised or returned
- Evidence: source-count, grep releasedTick over the whole RimMandrake checkout: the hits outside this file are Ignition's own unrelated field; in JawaBenchPenTools.cs it is declared at 37 and written at 174, never read; no Python reader of a releasedTick reply field (it is not in any reply)
- Smallest fix: delete the field and its initialiser
- Cost of the change: touches lines; revert-commit; regression risk: the live bridge_bundle_proof pen rows exercise release and pin; nothing reads the field, so they cannot tell

```
private sealed class PenStash { public IntVec3 cell; public Rot4 rot; public int releasedTick; public int mapId; }
...
PenStashes.Add(p, new PenStash { cell = cell, rot = rot, releasedTick = TicksGameSafe(), mapId = map.uniqueID });
```


## Polish (reported once, not acted on alone)

- **invoke-without-cancellation-token** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSocietyTools.cs` (`18 of 21 MainThread.InvokeAsync calls in the unit`): 18 InvokeAsync calls (Society 10, Stat 3, Pen 2, Misc2 2, TypeInspect 1) omit cancellationToken, against the skill's 'Always pass cancellationToken'; the harm when frames stop is unmeasured. (classed: a project rule with its harm unmeasured: RimMandrake returns an unproved concern as polish)
- **map-generate-success-ignores-failed-finalize** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSocietyTools.cs`:807-812 (`WorldTileMapGenerate`): not handled: success stays true when a finalize step failed; Utils/stage_map.py:221 (must()) and WreckedMachines/validation.py:907 read only success, not mapFinalize.failedSteps. (classed: needs an engine finalize step to throw: rare by RimMandrake's method)
- **map-generate-partial-write-unreported** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSocietyTools.cs`:745-772 (`WorldTileMapGenerate`): not handled: the biome write (745) and a created parent Settlement (751-767) stay in the world when GetOrGenerateMap then throws or returns null, and the refusal does not say so.
- **tilegen-diagnostic-logs-every-call** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSocietyTools.cs`:746-776 (`WorldTileMapGenerate`): The TILEGEN_SILENT_REUSE_1 diagnostic still writes two Log.Message lines per call though its item is closed and the map.Tile guard stands; remove when the file next changes.
- **gene-set-apply-not-read-back** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSocietyTools.cs`:1298-1313 (`GeneRandomSet`): success=true after applying the gene set with no comparison of xenogeneCountAfter to geneCount; the design rule is to read back.
- **reimplant-success-true-if-already-same** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSocietyTools.cs`:1211 (`GeneReimplant`): not handled: a recipient that already carried the caster's xenotype reads copied=true whether or not ReimplantXenogerm did anything.
- **severity-state-check-claim-overstated** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSocietyTools.cs`:1347-1349, 1406-1421 (`PawnSeverityAdjust`): The Description says CheckForStateChange runs 'every time', but the removed-hediff branch returns without calling it.
- **settlement-remove-swallows-gameover-check** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSocietyTools.cs`:908 (`SettlementRemove`): try { Find.GameEnder.CheckOrUpdateGameOver(); } catch { } drops a throw in silence after a forced abandon.
- **room-get-zero-rooms-inference-wrong-with-errors** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStatTools.cs`:229-234, 303-313 (`RoomGet`): not handled: the Description's 'roomsFound 0 with outdoorsSkipped 0 means every cell was impassable' is false when outdoorsCheckErrors > 0; the Description does not name that count.
- **stats-tools-cost-unmeasured** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStatTools.cs`:112-186, 484-495 (`PawnStats, ThingStats`): pawn_stats calls ShouldShowFor twice per StatDef and thing_stats indexes every thing on every map per call, on the main thread; no timing exists and callers are occasional validations.
- **projectile-limit-drops-names-silently** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchProjectileTools.cs`:77 (`ProjectileDamage`): Take(limit) drops every name past 500 (and all names at limit<=0) with success true: they are in neither rows nor notFound; no caller in the repo passes that many.
- **texture-export-overwrites-any-path** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTextureExportTools.cs`:48-71 (`TextureExport`): A tool declared READ ONLY overwrites any existing file at the absolute path it is given and never checks the .png extension; Utils/scene.py treats it as read-only on that word.
- **calm-letters-putback-reads-wrong-after-clear** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalmProfile.cs`:205-217, 258-260 (`Letters, ClearSite`): not handled: with clear=true, a thing carrying CompProximityLetter that ClearSite vanished cannot be put back, so its letters entry is named NOT put back though nothing was lost; which things carry the comp is unchecked.
- **calm-breach-trace-drop-uncounted** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCalmProfileCore.cs`:228-233 (`Breaches.Add`): EmitTap's -1 (the writer dropped the row) is ignored, so a breach missing from the run trace is counted nowhere; no Python reader of trace breach rows exists today.
- **nulltex-install-patches-off-main-thread** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchNullTextureProbe.cs`:86-118, 373-385 (`Install, NullTexProbe`): Install (Harmony.Patch on GUI.DrawTexture) can run on the bridge's worker thread while the main thread draws; no crash is recorded, and the traps file names JIT-during-patching crashes.
- **static-call-coerce-accepts-nan** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchStaticCallArgsCore.cs`:55-56 (`Coerce`): float and double accept NaN and Infinity, so jawa/comp_set can write a non-finite value into a comp field; JawaBenchWorldArgsCore refuses non-finite numbers, this core does not; no caller sends one.
- **hose-bend-pass-on-few-lays** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchFlowWorksPlaytestHose.cs`:109-125 (`GScnHoseBend`): Lays refused for any reason drop out of 'laid', so PASS 'all N lays hold' can rest on 1 of 12 targets; only lead-out refusals are counted separately.
- **world-args-harness-exit-always-zero** at `src/RimMandrake/bridgetools/WorldArgsSelfTest/Program.cs`:513-514 (`Main`): Main returns 0 even when a unit prints FAIL; only selftest_world_args_core.py's line parse turns it red (WorldTaps returns _bad==0?0:1).
- **world-args-wall-clock-assert** at `src/RimMandrake/bridgetools/WorldArgsSelfTest/Program.cs`:395-398 (`range.intmax_terminates_and_clips`): The unit asserts < 2000 ms of wall time, so a loaded machine can read FAIL on correct code.
- **tps-settings-unit-leaks-temp-dirs** at `src/RimMandrake/bridgetools/TpsMathSelfTest/UnitsSettings.cs`:527-532 (`LoadText`): Each LoadText makes a new tpsunit_* folder under the system temp path (Units.TempDir) and nothing deletes it: 8 folders per run from this file.

## Next version

- **settlement-remove-map-surface-only** at `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSocietyTools.cs`:925-931 (`SettlementRemove`): mode='map' reads the tile on the Surface layer only, so a seabed map made by world_tile_map_generate layer= cannot be dropped.

## Pedantic (3, never acted on)

- room-isoutdoors-duplicates-field; dirty-regions-rebuilt-name; caravan-negative-tile-treated-as-omitted

## Summary

- Counts: 4 Problems (2 dead-code, 1 promise-not-kept, 1 duplicate-decider), 0 declined, 0 open questions, 20 polish, 3 pedantic, 1 next version. Outcome ledger: none written; no Problem is settled yet.
- Top Problem: `read-tools-refused-as-mutations`. The client `rimbridge_client.py` judges `jawa/pawn_stats`, `thing_stats`, `room_get`, `projectile_damage` and `startup_types` to be mutations (measured), so live validation reads get refused after any UNKNOWN-outcome call. The fix is outside the unit, so the action is return.
- Token lens: not applicable. No file in the unit calls a model.

## Skill friction

- The skill's step 5 keeps a rare failure as a Problem when its impact is large enough, and it keeps an unproved claim that has a concrete case as an unverified Problem. RimMandrake's `rimflow/roles/code_review.md` classes both as polish. I followed RimMandrake, as `project-appendices.md` says to. That made `map-generate-success-ignores-failed-finalize` and `calm-letters-putback-reads-wrong-after-clear` polish, and either could be read as a Problem under the skill's general rule.
- `project-appendices.md` names `CODE_REVIEW_STANDARD.md` at the RimMandrake repo root as "the measure". No such file exists in the checkout (searched to depth 3).
- The lint accepted a `could_not_look` polish line that had no `evidence_kind`. That is correct, but the output-formats reference never says whether `evidence_kind` is needed on non-Problem findings.
