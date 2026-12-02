# How broad are the in-game reruns?

The plan (MEASURED) for Gimme Some Slack 0.3.0 schedules 225 of 226 checks. This page asks how much of that plan
comes from the change and how much comes from the size of each check's declared inputs.
[Source plan](../2026-12-01-slender-pipeline/ingame-delta/proof.md)

## 1. Census of test-table declarations

MEASURED at `9d987987914`. I parsed every current `design/concepts/<Mod>/version/test_table.json`,
selected the live Stage 6 rows as `maturation.ingame_tests` does, and joined `exercises.json` by check ID.
The paused raids outside those counts are MEASURED 1 for FlowWorks and 5 for Graffiti. The declaration columns
overlap. A Python entry is a `.py` file with a named entry. Defs include declared Defs and Patches folders.
“None” is an explicit declaration of no C# exercise. MEASURED 0 eligible rows have an empty relation declaration.

| Mod | Checks | Whole C# file | Named C# parts | Followed C# parts (`::~`) | C# folder | Defs or patches | Python entry / file only | Whole mod | Explicit none |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| GimmeSomeSlack | 226 | 214 | 0 | 0 | 0 | 3 | 226 / 0 | 2 | 0 |
| FlowWorks | 62 | 39 | 0 | 0 | 13 | 2 | 57 / 5 | 0 | 0 |
| Pyrelands | 42 | 38 | 20 | 35 | 5 | 1 | 41 / 1 | 1 | 1 |
| ExplosiveKnockback | 65 | 65 | 0 | 0 | 0 | 1 | 11 / 0 | 0 | 0 |
| Graffiti | 27 | 2 | 0 | 0 | 0 | 0 | 27 / 0 | 0 | 0 |
| LeaningScrub | 79 | 0 | 0 | 0 | 0 | 0 | 79 / 0 | 0 | 0 |
| WreckedMachines | 27 | 0 | 0 | 0 | 0 | 0 | 27 / 0 | 27 | 0 |

MEASURED spread of distinct C# paths written per check. Each pair gives files × checks. Folder expansion counts
tracked C# files. Whole-mod scope is counted separately. [Input kinds and C# spread by check](check_declarations.tsv)

| Mod | Explicit C# paths × checks | Range with C# folders expanded |
| --- | --- | ---: |
| GimmeSomeSlack | 0×12, 1×2, 2×7, 3×1, 4×3, 7×2, 14×37, 15×4, 16×4, 17×3, 18×2, 21×3, 22×6, 23×7, 24×4, 30×1, 34×55, 36×24, 37×8, 38×5, 39×1, 40×1, 42×5, 46×2, 47×3, 48×1, 50×2, 51×4, 54×8, 56×3, 57×1, 59×1, 61×1, 64×1, 125×1, 127×1 | 0–127 |
| FlowWorks | 0×23, 1×9, 2×4, 3×4, 15×1, 18×1, 19×1, 21×1, 24×2, 25×1, 26×1, 27×1, 28×1, 29×1, 31×2, 32×2, 35×1, 36×1, 42×1, 44×2, 45×1, 53×1 | 0–553 |
| Pyrelands | 0×3, 1×2, 2×2, 3×1, 7×4, 8×10, 9×7, 10×2, 11×1, 12×4, 13×2, 14×3, 17×1 | 0–61 |
| ExplosiveKnockback | 1×6, 2×4, 3×55 | 1–3 |
| Graffiti | 0×25, 1×2 | 0–1 |
| LeaningScrub | 0×79 | 0–0 |
| WreckedMachines | 0×27 | 0–0 |

[Per-file declaration counts and majority file names](csharp_file_counts.tsv) give direct, folder and whole-mod
counts, including zeros for the mod's other tracked C# files. They also show stale explicit paths and which
folder declarations cover those paths if they return. The majority columns name paths in scope for
more than half of a mod's checks at whole-file granularity, with and without the missing-scope fallback.
A change to a mapped member can reach fewer Pyrelands checks.

- MEASURED Slack has 35 majority files including whole-mod rows. The most-declared file,
  `Aerial/ConduitStyles.cs`, covers 143 checks with those rows. ExplosiveKnockback has 3 majority files.
  `RM_MapComponent_Knockback.cs` covers 63, and `RM_KnockbackMath.cs` and `RM_KnockbackProof.cs` cover 56 each.
- MEASURED Pyrelands has 6 majority files at file granularity. WreckedMachines has 16, each covered by all 27
  whole-mod rows. FlowWorks, Graffiti and LeaningScrub have 0 majority files by declaration alone.
- Any shipped C# change also sends back checks with no declared shipped C# and no explicit opt-out. Those checks
  alone form a majority in Graffiti (MEASURED 25 of 27 for each of its 38 shipped C# paths) and LeaningScrub
  (MEASURED 79 of 79 for each of its 42 shipped C# paths). The TSV lists the paths and counts for this fallback.
  For FlowWorks, MEASURED 39 shipped files cross the halfway mark when the fallback is added to
  direct and folder scope. See part 4 for the ranked files and indirect relations.

## 2. What the Slack change reaches

MEASURED from the [previous plan](../2026-12-01-slender-pipeline/ingame-delta/gss-030-plan.tsv).
The target is `402091b312`. Its 225 scheduled rows are 212 touched rows and 13 without a prior row.
`sc_statics_new_game` is the one carried row. The touched rows compare against 8 source commits.
MEASURED 188 use `1e22ca37eb`, 18 use `b77e4e3144`, and 6 use another commit, one row each.
The carried row also uses `b77e4e3144`. A read-only repeat with `build_match.rows_before` and
`rerun_relation.relate` reproduced all the plan decisions.

[Changed shipped C# by hunk and prior commit](slack_030_csharp_hunks.tsv) maps `git diff -U0` old and new
lines to their enclosing C# declaration with the C# syntax parser. The file inventory comes from the
source projects and DLL input stamps used by `rerun_relation.shipped_cs`. The map includes shared compiled
source, fields and type declarations, and marks file scope, comment-only hunks and DLL stamp changes whose
source snapshots do not prove the DLL delta. Offline SelfTest projects are outside this live map.
For the oldest baseline, MEASURED 22 shipped C# files have hunks or stamp differences. They include
`CordSlacken.Unbend`, `CordBuilder.LayEdge`, `CordWorldAdapter.FullBase`, `AerialProbe.Run`,
`AerialMath.LayFallen`, and `FloorEndShock.RebuildContacts`. Changes since `b77e4e3144` are in
MEASURED 5 shipped C# files, including `CordBuilder.IntoArt`, `CordBuilder.EndDecor`,
`CompAerialAnchor.TryLink`, and `RM_MapComponent_Aerial.TryAutoLink`. Two of those members are the
pump cord-entry fix, which still reaches checks that lay floor cords through the same methods.

[Evidence for every touched row](slack_030_touched.tsv) follows the row's producer, bridge calls and necessary
scene setup. A named member is a source path that a valid scripted opportunity can reach on at least one side
of the diff. The class counts are MEASURED under that reading. Which paths the game actually ran is UNMEASURED.

| Offline class | Checks (MEASURED) | What the evidence supports |
| --- | ---: | --- |
| REACHES A CHANGED MEMBER | 211 | A changed method is reachable through the check's calls or setup. |
| DOES NOT REACH ONE | 1 | The removal reading loads its save with Slack absent. The input save was made with Slack. |
| UNKNOWN | 0 | The source path or Slack-absent observation was readable for each row. The saved input still has an unresolved dependency. |

The table gives MEASURED 94 witnesses through `AerialProbe.Run`, where many commands share one method.
For example, the icons and draw-layer commands return before the new `fallenpts` branch. They reach the
changed method with a different verb. The [earlier plants](../2026-11-21-rerun-only-related/evidence/gss_030_plant_reach.out.json)
changed `Unbend`, `UnkinkFallen`, `FallenPts` and the settings tooltip on a different source snapshot.
They measured **planner** decisions for synthetic entry types and real declarations. For instance, the
`FallenPts` plant selected both `sc_spans` and `sc_pole_icons_loaded`. The plants give no game trace.
In the target, `LayFallen` reaches `FallenUnkink.Polish` by reflection. A search for direct calls misses that edge.

The blind read traced the switch-light setting, settings round trip and cutscene control through `Apply`, which
invalidates the cord snapshot and regenerates the cord layer. The enabled rebuild reaches `CordWorldAdapter.FullBase`.

**225 is the honest plan at the available resolution.** The declarations are broad, and the change also
reaches shared runtime methods. A method can run while its changed branch does no work for a scene.
Conversely, a source read can miss engine callbacks, state shared across checks, XML bindings, reflected calls,
and setup or save provenance. Carrying a check that should rerun is a missed regression. Among the
212 touched rows, no class is safe to carry as a group. Even the removal reading needs a verified unchanged
input save and producer to carry safely. Its previous result records the bridge-only read and no pinned input
save identity. The evidence supports MEASURED 0 additional safe carries on this record.

## 3. Ways to narrow the plan

**Use the member declarations the relation already supports, for a small number of costly scenes with
a source path the next builder can verify.** Keep whole-file declarations where the check reads the source,
uses shared runtime code or has a dependency the builder cannot rule out. Pyrelands already supplies named
members and `::~` in its [declaration file](../../concepts/Pyrelands/version/exercises.json).
The existing [relation boundary](../2026-11-21-rerun-only-related/boundary.md) defines the syntax and fallback.
The costs below are ESTIMATE worker time, based on the work listed in each row. Game time per scene is
UNMEASURED. Shared proof rows run in batches, so fewer scheduled rows need not save a game load.

| Option | What it needs | Build cost (ESTIMATE) | Cost per version (ESTIMATE) | What protects against a wrong carry |
| --- | --- | --- | --- | --- |
| Compute members from diff hunks | No game, C# build or bridge change for the diff itself. Existing whole-file declarations still need a member input or a proven scene-to-member map. | 8–16 h to resolve syntax, old and new bindings, and test the fallback. A general scene reach map is separate work. | 5–15 min to inspect unresolved hunks for a small increment. Those files keep their existing checks due. | Treat additions, removals, engine hooks, file-scope changes, unmatched members, and DLL/source disagreement as whole-file until resolved. Test both old and new sides. A clean hunk map answers what changed and still needs evidence of what the check uses. |
| Record reach in a live scene and reuse it | Game, an instrumented C# build, a generic bridge trace/read function, and a way to bind the resulting record to the scene and built inputs. No hand-written member lists for traced scenes. | 16–32 h to instrument, bind and validate, plus the existing acceptance run for each traced fixture or batch. | Record during an already owed visit. Refresh each affected fixture when its inputs or reached members change. The added trace time is UNMEASURED. | A trace proves that a path ran. A single input misses alternate branches. Carry only with bounded, reviewed inputs and complete coverage of the required paths. Keep blind spots due and plant a fault behind a path the trace missed to test that fallback. |
| Write member declarations in the existing sidecar or table | A hand edit of declarations and their evidence. No game, new bridge function or C# build for a closed source path. Existing acceptance supplies evidence where a live dependency needs checking. | About 1–2 h for a small pilot, budgeting 10–20 min per scene for 5 scenes plus a read. The relation already reads this format. | 15–30 min for a small increment to check the edited scenes and affected member paths. Keep broad scope where a path remains open. | Follow the row's producer and setup into both builds, including callbacks, XML, reflection, shared state and built source. Test with a plant in a reached member and another in an unrelated member. A missing plant hit alone cannot prove a safe carry. Preserve whole-file scope for every unresolved dependency. |

The next builder can make these declaration edits when the mod advances.

- Start with costly, separate scenes whose bridge verb, fixture and C# call chain can be read as a unit.
  Add scoped declarations in `version/exercises.json`. Where a whole-path line in `test_table.json` also
  covers the file, replace that line in the same version or the whole path still wins.
- Add a shipped C# scope to a row that has none once its producer and setup are known. Use explicit `none`
  only for a closed path that exercises no shipped C#. A scene with a saved input also needs the save's
  identity and the build that produced it.
- Keep the broad shared builder, the probe dispatcher, settings and whole-mod log scopes wherever the scene
  can reach them. A stable bridge command can earn a smaller scope when its dispatch and shared setup are
  both proved. A callback or an unknown dependency keeps the row due.

Slack under this recommendation is **ESTIMATE 225 of 226** for the historical comparison. The MEASURED
212 touched and 13 first readings remain due with this record. The member witnesses show shared code reach,
and the remaining rows lack complete exclusion evidence. The recommendation buys narrower scope for future
small edits where a builder can prove independence. The measured reduction in this work is zero.

A change only in `rerun_relation.py` and its selftest can map changed members, but it cannot supply the
missing scene dependencies. Matching row names to methods or inferring absence from the plants would
permit a false carry. This job therefore lands the measurement and leaves the relation in service.

## 4. FlowWorks 0.2.0

MEASURED at the census snapshot, the most frequently named C# paths in the table and its sidecar are
`RimMandrakeFlowWorks_DefOf.cs` (22 direct declarations),
`JawaBenchFlowWorksTools.cs` (22, in the companion), and `RM_MapComponent_Excavation.cs` (21).
With folders expanded their counts are MEASURED 23, 22 and 22. If “of FlowWorks” means files inside the
mod folder, the third slot is a MEASURED six-way tie at 19 direct declarations each. Replacing the
companion file with any of those tied paths gives the same totals below.
[Per-file census](csharp_file_counts.tsv)

- **Today, ESTIMATE 53 of 62.** This assumes a semantic change to the named files with the same type links,
  all other inputs held fixed, and a usable prior PASS for each check. MEASURED 23 distinct rows cover the paths
  directly or through a folder, and 24 additional rows have no scope in a shipped FlowWorks C# input.
  Those 24 rerun when either shipped file changes. MEASURED 6 further rows reach the files through the
  relation's C# type-name expansion. It reads those inferred files whole for these rows. The six rows are
  `LCB_LIT_CHEMFUEL_BLAST_THROWS`, `WATER_ONE_SURFACE_LIVE`, `sc_dig_controls`, `sc_pit_depth_look`,
  `sc_tank_port_first_hose` and `sc_tar_sheet_fire`. The declarations and the shipped paths come from the
  table, sidecar and DLL stamps at the census snapshot. The type links come from `Relation.cs_named_files`
  at the same snapshot.
- **Under the recommendation, ESTIMATE 53 of 62** using breadth alone. It gives no proved member exclusions.
  Each future exclusion needs the actual hunks, the row's closed scope and a usable prior result. New or
  unproved rows stay due. The actual first visit's plan is UNMEASURED here.

The raw `test_table.json` by itself ranks `Building_LiquidTank.cs` first (MEASURED 3 direct references),
with a MEASURED four-way tie at 2. The planner also reads `exercises.json`. If the raw rankings supply the
hypothetical changed files, the same model gives ESTIMATE 9 when none of the chosen files ships in the
snapshot, or 35–39 across the choices that include shipped C#. These are different hypothetical edits.

## Rule text owed

The existing rule already covers unresolved reach. If member scope is later written into a rule, use this line.

> Use a member only when the check's exercised path and the old and new build inputs can be read. When the mapping
> is incomplete, the affected check runs again.

This offline measurement gives no basis to lift `stage:in_game`. No game or mod ran, and no mod,
test table or pipeline code was changed.
