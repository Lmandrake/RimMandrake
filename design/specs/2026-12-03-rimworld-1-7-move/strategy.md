# The move of our codebase to RimWorld 1.7: the strategy (2026-12-03)

Item `RIMMANDRAKE_WRITE_ONE_SEVEN_MOVE_STRATEGY_REBUILD_OR_REAL_CHANGES`. This page is design text. It changes no mod,
no tool and no test.

## The short answer

- **For the game code, 1.7 is a load, not a rebuild.** Our 1.6 DLLs load on 1.7. All 305 patched game methods exist
  with the same signature, and our self-reports show `missing 0` on 1.7. [measured]
- **One real code change is owed: FlowWorks' swim-grid copy.** The fix is known and builds on both versions. [measured]
- **Drawing has one real fault.** Gimme Some Slack's ground cords draw as flat dark brown lines on 1.7. The cause is
  not known. [measured for the fault; UNMEASURED for the cause]
- **Our tools need real changes.** C# builds lose their default reference folder. About 50 files name the old exe,
  the old `RimWorldWin64_Data` folder or the old `Player.log` place. JawaBench loses two instruments. [measured]
- **His rule holds.** No validation suite runs on 1.7 by default. Each mod gets one selective probe (§Selective probes).

The marks: `[measured]` means that an input page or a file read in this run holds the reading. `[guess ~N%]` is an
estimate. `UNMEASURED` means that no page holds the answer, and the probe that would measure it is named.

The input pages, read whole on 2026-12-03:

- R = `design/RimMandrake/rimworld_1_7_modder_research_2026-12-03.md` (web research)
- D = `design/RimMandrake/rimworld_1_6_vs_1_7_source_diff_2026-12-03.md` (game code, 1.6 against 1.7)
- L = `design/specs/2026-12-03-rimworld-1-7-first-load/readings.md` (the first four loads on ArchBig)

## 1. Do our mods with C# run on 1.7 unchanged, need a rebuild, or need real changes?

- **Most run unchanged.** Ludeon says that 1.6 DLLs load on 1.7 "without even needing to be recompiled" (R fact 4).
  The 1.7 loader redirects `UnityEngine.*` to `UnityStubs.dll` (R §What a mod author must do). [measured: fetched]
- **Our code binds.** All 6,341 game members that our 77 committed DLLs call bind on 1.7. All 3,793 overrides keep
  their base method. All 47 Unity types and 265 Unity members exist in `UnityStubs.dll` (D §Short answer). [measured]
- **The count of mods.** ArchBig deploys 105 mods, and 84 of them load C# assemblies (R fact 5). D read 77 DLLs of
  ours. The gap of 7 is not explained on either page. [measured for both counts; UNMEASURED for the gap. Probe:
  list the 84 against the 77 by name.]
- **One real code change: FlowWorks.** `RM_Swim.Patch` calls `new NativeArray<ushort>(NativeArray<ushort>,
  Allocator)` (`src/RimMandrake/FlowWorks/Source/Swimming/RM_Swim.cs:1042-1044`). 1.7's `UnityStubs.dll` has no such
  constructor (D §Short answer). [measured] The call fails with `MissingMethodException` when dug cells change the
  swim grid. [guess ~85%, D] The fix: allocate with `(n, Allocator.Persistent, NativeArrayOptions.UninitializedMemory)`,
  then `CopyFrom(src)`. Both members exist on 1.6 and 1.7. Item `RIMMANDRAKE_FIX_FLOWWORKS_SWIM_COPY_FOR_ONE_SEVEN`.
- **Readouts and tracers, not play.** `Shader.GetPropertyName` and `GetPropertyType` are stubs on 1.7. Their callers are
  `RM_WorldLook.ShaderProps` (BiomesShell) and `MovingDunesTintProof`. NullTexTrace and LoadTracer lose their targets
  (D §Short answer). Neither changes play. [measured]
- **A rebuild for `net10.0` is not needed to run.** It is needed only to declare 1.7 in `About.xml` honestly, or to
  use a 1.7-only type such as `MaterialDef` (R §What a mod author must do; D §Short answer). [measured: fetched]

## 2. Which Harmony patches does Harmony 3 refuse or silently skip?

- **Refuse: none seen.** D checked `__instance`, `__result`, `___field` and named arguments in all 448 attribute patch
  classes: 0 problems. The checker was seen red on planted faults first (D §Method). [measured]
- **On load: none seen.** On loads 2, 3 and 4, the 18 `Harmony: patched N, missing M` self-reports equal ArchSmall's
  1.6 log, each one `missing 0`. No line names a rejected patch (L §One row for each load). [measured]
- **Skip silently: none predicted for transpilers.** Every method that one of our transpilers reads has the same raw IL
  on 1.7, short branch forms included (D §The transpilers). [measured]
- **What a static read cannot see.** .NET 10 can inline a small method, so a patch on it may not run every time (D
  §What this page does not prove; R §Harmony). A transpiler that matches nothing logs nothing. So the log is not
  proof. The behaviour of each mod is. UNMEASURED. The probes of §Selective probes read the behaviour.
- **Two loads only.** The loads covered the lists of Ignition, FlowWorks, Gimme Some Slack, ExplosiveKnockback,
  Pyrelands and WreckedMachines (L, loads 2 to 4). A patch of a mod not on those lists did not load on 1.7. UNMEASURED.

## 3. What changes for our drawing code?

- **The game drawing code is the same.** Each patched drawing method has the same IL. Each Unity drawing member that
  we call exists in the stubs and does work (D §Gimme Some Slack, §Unity types). [measured]
- **The engine under it is new.** Waylith draws on Vulkan, not Unity. 1.7 adds `MaterialDef`, `ShaderDef` and GLSL 450
  shaders. Texture coordinates are flipped against Unity (R §Ludeon's documentation). [measured: fetched]
- **Our mods use vanilla shaders only.** Gimme Some Slack draws through `ShaderDatabase` and `ShaderTypeDef` (D §Gimme
  Some Slack). The GLSL rules apply only to a mod's own shaders. No mod of ours ships an `AssetBundles` folder (R
  fact 5). [measured]
- **Static atlases now evict their source pixels.** `BakeStaticAtlases` calls `EvictAtlasSourceTextures` on 1.7.
  FlowWorks, Graffiti and RustChrome read pixels (`GetPixels`, `ReadPixels`, `GetRawTextureData`) (D §The one game
  method with a real change). Whether they read an atlased texture: UNMEASURED. Probe: Graffiti and FlowWorks rows below.
- **Ignition draws as on 1.6.** The whole-fire station at tick 6702 matches the 1.6 capture. No smoke, ember, shader or
  texture fault was seen (L §What Ignition looks like on 1.7). [measured]

### Gimme Some Slack, the first case

- **Draws right:** cord paths, poles, overhead spans, plugs, junction knots, sparks, switches, lamps, batteries, wall
  shadows, the gravship pad (L §Gimme Some Slack on 1.7). [measured]
- **Draws wrong:** every ground cord is a flat dark brown line. On 1.6 the cords at station 1 are rust-flecked, and at
  stations 15 and 39 striped. No log line names the fault (L §Gimme Some Slack on 1.7). [measured]
- **The first theory: the texture repeat.** A ground cord tiles its strand texture along its length. The `u` coordinate
  grows past 1 (`src/RimMandrake/GimmeSomeSlack/Source/SectionLayer_RM_MessyCords.cs:204`). The mod sets
  `tex.wrapMode = TextureWrapMode.Repeat` after the texture loaded (`src/RimMandrake/GimmeSomeSlack/Source/CordMaterials.cs:160`,
  also lines 180, 313 and 400). If Waylith fixes a texture's sampler at load, the late change has no effect. A clamped
  sampler then repeats the edge column of the texture along the whole cord, and the cord reads as one flat colour.
  [guess ~60%]
- **Other theories.** The far-zoom LOD material (`SectionLayer_RM_MessyCords.cs:54`) draws at the capture zoom
  [guess ~15%]. The flipped texture coordinates put the `v` axis on a flat row of the texture [guess ~15%]. Something
  else [guess ~10%].
- **The overhead spans draw right.** Whether they use the same strand materials: UNMEASURED. If they do, the
  difference between the spans and the ground cords decides between the theories cheaply.
- **The station signs draw larger text.** The signs are JawaBench review signs, a tool, not the mod (L §Not plug and
  play). The fault spoils walk captures of every mod. [measured]

## 4. Which tools of ours name the old exe, the old Managed folder or the old Player.log folder?

A grep of origin/main at `da352c4811` on 2026-12-03 for `RimWorldWin64` and `Player-prev.log`, outside the selftests,
finds 54 files. 24 selftests also match. [measured] The classes below come from the match counts of each file; a class
for a file with a bare `RimWorldWin64` match is read from one line. [guess ~90% for each class]

- **Fixed, with the 1.6 name kept as a fallback (4):** `src/RimMandrake/Utils/game_instance.py`,
  `src/RimMandrake/Utils/game_paths.py`, `src/RimMandrake/Utils/launch_behind.py`,
  `src/RimMandrake/Utils/rimbridge_client.py` (commit `f79779bc`, L §Tool changes). [measured]
- **The C# build reference folder: 87 build files.** 87 csproj, props and targets files under `src/RimMandrake` name
  a `RimWorldWin64_Data\Managed` folder (88 lines). 85 lines default `RimWorldManaged` to
  `C:\Program Files (x86)\Steam\steamapps\common\RimWorld\RimWorldWin64_Data\Managed`. One defaults it to
  `D:\SteamLibrary\steamapps\common\RimWorld\RimWorldWin64_Data\Managed`. One builds it from `$(RimWorldDir)`.
  `src/RimMandrake/Utils/winbuild.py` passes no override. [measured] On 1.7 that folder is gone (R fact 6). On SteveDesktop, `C:` holds no game, and
  `D:\SteamLibrary` holds 1.7.5028. The only 1.6 `Managed` folder on SteveDesktop is Steve2's copy,
  `D:\ClaudeWork\rimmandrake\instances\b\game\RimWorldWin64_Data\Managed`. [measured] Ignition's DLL was rebuilt at
  15:33 PST, after ArchBig updated (commit `aa666b93b4`). The route that build took is not recorded. Whether a build
  finds its references now on either machine: UNMEASURED. Probe 0 below.
- **Process name `RimWorldWin64` or `RimWorldWin64.exe`:** `src/RimMandrake/Utils/art/enact.py`,
  `src/RimMandrake/Utils/belt_watchdog.py`, `src/RimMandrake/Utils/coldstart_crashes.py`,
  `src/RimMandrake/Utils/load_policy.py`, `src/RimMandrake/Utils/modcheck/live_queue/prep_wsl.py`,
  `src/RimMandrake/Utils/steve_reading.py`, `src/RimMandrake/Utils/telemetry/games_serve.py`,
  `src/RimMandrake/Utils/tps_observer.py`, `src/RimMandrake/Utils/live_log_check.py`,
  `src/RimMandrake/Utils/focus_probe.py`, `src/RimMandrake/Utils/focus_heal.py`, `src/RimMandrake/Utils/game_focus.py`,
  `src/RimMandrake/Utils/planet_atmosphere_cost.py`, `src/RimMandrake/Utils/testq/archmagi_phases.py`,
  `src/RimMandrake/Utils/testq/fault_monitor.py`, `src/RimMandrake/Utils/testq/invalid_class.py`,
  `src/RimMandrake/rimflow/probe.py`, `src/RimMandrake/rimflow/gemini_worker.py`,
  `src/RimMandrake/bridgetools/crash_watch.sh`, `src/RimMandrake/bridgetools/launch_ready.py`,
  `src/RimMandrake/bridgetools/prove_tps_startup_no_bg_jit.py`, `src/RimMandrake/Pyrelands/preflight_pyrelands.py`,
  and the test fake `src/RimMandrake/Utils/fake_two_games.py`.
- **The old `RimWorldWin64_Data` or `Managed` folder:** `src/RimMandrake/Utils/donor_pack_port.py`,
  `src/RimMandrake/Utils/extract_bundle_textures.py`, `src/RimMandrake/Utils/ilprobe/meta.py`,
  `src/RimMandrake/Utils/ilprobe/meta_core.py`, `src/RimMandrake/Utils/lint_harmony_targets.py`,
  `src/RimMandrake/Utils/preflight_bridge.py`, `src/RimMandrake/Utils/rimplace/plan.py`,
  `src/RimMandrake/Utils/save_class_census.py`, `src/RimMandrake/Utils/source_index/decompile.sh`,
  `src/RimMandrake/bridgetools/build.py`, `src/RimMandrake/bridgetools/nulltex_probe.py`,
  `src/RimMandrake/RustChrome/validation.py`, `src/RimMandrake/HugeThings/northstar/measure_reefback_calf.py`,
  `src/RimMandrake/HugeThings/northstar/measure_reefback_combat.py`, and FlowWorks' replay host
  `src/RimMandrake/FlowWorks/Source/Replay/Mono/Host/MonoHost.cs:29`. Each of these is right only on a 1.6 install.
  The Conductor ordered `game_paths` to give a 1.6 install to every reader of game data (note of 2:58 PM PST on item
  `RIMMANDRAKE_PROTECT_ONE_SIX_GAMES_STEAM_UPDATED_ARCHBIG`). Whether these files go through `game_paths`: UNMEASURED.
- **The root `Player.log` and `Player-prev.log`:** `src/RimMandrake/rimflow/wrapup.py`,
  `src/RimMandrake/Utils/wrapup_debt.py`, `src/RimMandrake/Utils/harvest_log.py`,
  `src/RimMandrake/Utils/harvest_donor_free.py`, `src/RimMandrake/Utils/tps_record.py`,
  `src/RimMandrake/ExplosiveGrowth/validation.py`, `src/RimMandrake/LoadTracer/validation.py`, and in game code
  `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsSampler.cs:332`. 1.7 writes
  `...\Logs\Player.log` and keeps one previous log (L §Not plug and play, §Evidence). The name of the previous log on
  1.7: UNMEASURED.
- **Comments only (4):** `src/RimMandrake/EnvironmentalHazards/Source/RM_LivingProduceExtension.cs:24`,
  `src/RimMandrake/Inhabited/Source/InhabitedReport.cs:16`, `src/RimMandrake/StructureInjections/Source/RimplacePlan.cs:8`,
  `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTerrainTools.cs:31`. No change is owed.
- **JawaBench in game:** the null-texture probe finds no `GUI.DrawTexture` overload, and the TPS sampler stops on
  `Profiler.GetAllocatedMemoryForGraphicsDriver` (L §Not plug and play). [measured]
- **The log format changed.** Each line has a time stamp and a stack. A count of errors must count only the head
  lines (L §Not plug and play). Each tool that counts errors in `Player.log` is exposed. Which tools count that way:
  UNMEASURED.

While the pipeline runs on 1.6 (§The order of the move), only the build folder and the tools that touch a 1.7 game
matter. The other files are right on a 1.6 game.

## 5. The frameworks that do not declare 1.7, against his Cherry Picker ruling

- **His ruling of about 2:05 PM PST 2026-12-03:** "Then include it in ALL mods from now on, so that there is in fact
  only a single thingdef list again. We never load without it." (ledger, item
  `RIMMANDRAKE_ENACT_CHERRY_PICKER_ON_EVERY_LIST_ONE_DEF_ACCESSOR_SWEEP_RETIRED`). [measured]
- **Cherry Picker on 1.7.** The fork that we load (Workshop 3521312241) declares 1.3 to 1.6. A comment of Oct 27 on
  its page reports a 1.7 fault: "at 1.7, deleting meals make foreign pawns spawn with 2147483647 meals" (R
  §Frameworks). [measured: fetched] Gimme Some Slack's small list holds `owlchemist.cherrypicker`, so load 4 loaded
  it on 1.7 with no Cherry Picker error (L, load 4; `design/concepts/GimmeSomeSlack/version/small_list.json`).
  [measured] Whether its cuts take effect on 1.7: UNMEASURED. Probe: the Cherry Picker row below.
- **The conflict.** His ruling puts Cherry Picker on every list. So every 1.7 probe loads a framework that does not
  declare 1.7. This is not a reason to drop Cherry Picker from a probe. A probe on 1.7 reads whether the cuts hold; if
  they do not, the probe names Cherry Picker, not the mod. See §Decisions, "Cherry Picker on 1.7".
- **HugsLib** declares 1.0 to 1.6 (R §Frameworks). No `About.xml` of ours and no small list names HugsLib or
  Prepatcher (grep of `src/RimMandrake` and `design/concepts/*/version/small_list.json`, 2026-12-03). [measured] So
  HugsLib matters only for a third-party mod that needs it.
- **Prepatcher** declares 1.4 to 1.6. The game redirects its assemblies to Ludeon's shim. A Prepatcher mod may load
  and lose its prepatches (R fact 8). No mod of ours uses it. [measured]
- **Harmony, VEF, Humanoid Alien Races, Camera+, Simple Camera Setting and Character Editor declare 1.7** (R fact 9).
  [measured]

## 6. One build for both versions, or a switch?

- **Recommendation: one build, the 1.6 build, for both versions, until a mod needs 1.7.** Our `net472` DLLs load on
  1.7 (§1). One build keeps one test result for one DLL. [guess ~85% that no mod needs a second build before the
  integration phase]
- **When a second build is owed.** When a mod declares 1.7 in `About.xml`, or uses a 1.7-only type. Then the mod gets a
  `net10.0` target and `LoadFolders.xml` entries `<v1.6>` and `<v1.7>`. Keep DLLs out of the root `Assemblies`
  folder, or both DLLs load and every patch applies twice (R §What a mod author must do). [measured: fetched]
- **A fix that must work on both versions uses members of both.** The FlowWorks fix is that kind (§1).
- **The build reference folder needs one home.** Today 87 build files name a 1.6 install path that is gone on both
  machines (§4). One override in `winbuild.py`, read from `game_paths` (a 1.6 install), would serve all 87. This is a
  new finding, not a ticket of this run (§Decisions, "The build reference folder").

The order of the move is its own section below.

## 7. Which game runs which version?

| game | machine | version now | evidence | proposed role |
|---|---|---|---|---|
| ArchBig | Archmagi, Steam install | 1.7.5028 rev893 | R fact 1; L header [measured] | his 1.7 sitting tonight; after it, his decision (§Decisions) |
| ArchSmall | Archmagi, own copy | 1.6.4871 rev590 | R fact 3 [measured] | 1.6 pipeline game |
| Steve1 | SteveDesktop, Steam `D:\SteamLibrary` | 1.7.5028 rev893 since 3:07 PM PST | `D:\SteamLibrary\steamapps\common\RimWorld\Version.txt`, read 2026-12-03 [measured] | the 1.7 probe game (§Decisions) |
| Steve2 | SteveDesktop, own copy | 1.6.4871 rev590 | `D:\ClaudeWork\rimmandrake\instances\b\game\Version.txt`, read 2026-12-03 [measured] | 1.6 pipeline game |

- **The route back to 1.6** is the Steam branch `version-1.6` (R fact 2). [measured: fetched]
- **How a check knows the version of its game.** `modset_builder.game_version()` reads the install's `Version.txt`
  (`src/RimMandrake/Utils/modset_builder.py:1576`). [measured] The guard that refuses a launch when the major.minor
  differs from the expected version is the acceptance test (a) of item
  `RIMMANDRAKE_PROTECT_ONE_SIX_GAMES_STEAM_UPDATED_ARCHBIG`. It is not on origin/main at `da352c4811`. [measured]
- **Proposed addition:** each live row (`maturation.py live-row`, `visit-row`) records the `Version.txt` of its game.
  Then a verdict names the version it was made on, and a 1.7 row never counts for a 1.6 bar. See §Offline simulation.

## Selective probes

His rule: "WE SHOULD NOT cause all of our validation suites to go red on default, that's a huge amount of tokens for
unknown problems. Let's do selective probe testing only." (2026-12-03, about 3:18 PM PST). So:

- No validation suite, nightly, Stage 6 visit or walk build runs on a 1.7 game by default.
- A probe is one load and one look. It decides one question. Its result is a line on this page or a probe file, not a
  bar, not a test table row and not a stage record. A FAIL files one fix for that mod, and nothing else goes red.
- One load serves several probes. The load uses the union of the small lists of the probed mods (`small_list.py
  check-joint`), with Cherry Picker (his ruling).
- A probe of a held mod waits for the lift of its hold. A probe is a live run, and a hold stops live runs.

| order | mod | the one question | PASS reads | FAIL reads | game | why a cheaper check cannot decide |
|---|---|---|---|---|---|---|
| 0 | all mods with C# (the build, no game) | Does `winbuild.py` build a mod against a 1.6 reference set on each machine now? | `BUILT` for one small mod (WreckedMachines, 16 C# files) on Archmagi and on SteveDesktop, and its `Assembly-CSharp` reference resolves to a 1.6 path | a missing-reference error, or a reference that resolves into a 1.7 install | no game: the build machines | Cheapest of all. No offline read tells which folder MSBuild takes; only a build does. |
| 1 | Gimme Some Slack | Why do the ground cords draw flat on 1.7: the texture repeat, the LOD material, or the flipped texture coordinates? | With the LOD setting off and the camera close, station 1 shows rust flecks and stations 15 and 39 show stripes, as in the 1.6 walk capture | Flat lines with LOD off. Then one bridge draw of the same strand material on a quad with `u` from 0 to 1, and one with `u` from 0 to 4: flecks on the first and a flat colour on the second mean the repeat. | ArchBig after his sitting, else Steve1 (1.7) | The static read (D) found every call present and working. The fault has no log line. Only a look shows a picture. |
| 2 | JawaBench (the review signs) | Why do the station signs draw larger text on 1.7? | The sign font height in pixels equals 1.6's at the same zoom | Larger | the same load as probe 1 | A tool fault that spoils every walk capture. No log line; only a capture measures text size. |
| 3 | Cherry Picker (all lists) | Do the cuts take effect on 1.7? | A bridge def read: `Apparel_GasMask` is a cut def (Cherry Picker leaves the ThingDef and blanks it: `tradeability` None, no `thingCategories`, market value 0, and the log names it among the removals), and `Apparel_VacsuitHelmet` is whole | `Apparel_GasMask` whole, or a Cherry Picker exception in the log | the same load as probe 1 | The cuts act at load in the game; the frozen dump is pre-Cherry-Picker (`infrastructure/state/facts/dump-is-pre-cherrypicker.md`). |
| 4 | FlowWorks | Does the swim copy fail, and do the swim and submerge drawings draw as on 1.6? | After the fix: a dug cell beside water changes the swim grid with no exception, and a swimming pawn draws submerged as on 1.6 | `MissingMethodException` in `RM_Swim.Patch`, or a pawn that draws dry in water | Steve1 (1.7), after the fix lands | The break is predicted by a static read at ~85%; only the runtime says whether `LaxMemberSignatures` covers it. The submerge drawing uses transpilers on `OverlayDrawer` and `DrawBatch` that only a look can judge. |
| 5 | Pyrelands | Do its plants and sand labels draw as on 1.6? | Its plant transpiler draws the plants of its biome as in its last 1.6 capture, and the sand label shows on mouse-over | A missing plant, a wrong plant picture, or no sand label | Steve1 (1.7) | Its `Plant.Print` transpiler logs the count of reads it swapped, and an error at 0 (`PyrelandsAshDust.cs`); only a look shows the plants. |
| 6 | ExplosiveKnockback | Does a knock-back throw a pawn and land it as on 1.6? | One staged explosion throws a pawn, and the pawn lands with no exception | No throw, or an exception that names the mod | Steve1 (1.7) | Few drawing files (2). Its patches bind (D), so one behaviour run is the cheapest proof of the inlining risk. |
| 7 | WreckedMachines | Do its wrecks spawn and draw on 1.7? | A wreck shows on the map with its own graphic | A missing graphic or an exception that names the mod | Steve1 (1.7) | One drawing file. The load log alone does not show a graphic. |
| 8 | Ignition | Done. | The whole-fire station draws as on 1.6 (L §What Ignition looks like on 1.7) | — | ArchBig, load 2 | Already measured: PASS. |
| 9 | Graffiti (held) | Do its paint marks draw, and does its pixel read work after the atlas eviction? | A painted mark shows and its pixel read returns the expected colour | A blank or black mark, or a read of zeros | waits for the lift of his hold | It reads pixels with `ReadPixels` (D §The one game method with a real change). Only a run shows if 1.7 kept the pixels. |
| 10 | LeaningScrub (held) | Do its plants draw as on 1.6? | Its plants draw as in its last 1.6 capture | A missing or wrong plant | waits for the lift of his hold | A `Plant.Print` transpiler, as Pyrelands. |

**The order and its reason.**

1. Probe 0 first. Every fix of every probe needs a build. It costs no game.
2. Probes 1, 2 and 3 share one load (Gimme Some Slack's list). Gimme Some Slack is the known fault, the case he named,
   and the mod at his walk. The signs and Cherry Picker cost nothing more on that load.
3. Probe 4 waits for the FlowWorks fix. A probe before the fix reads a known fault and buys nothing.
4. Probes 5, 6 and 7 can share one joint load. Drawing mods first: Pyrelands before the two others.
5. Probes 9 and 10 wait for the lift of a hold. No date is set.

Mods with C# that are outside the Maturation Pipeline get no probe of their own. Their Harmony self-report lines on
the probe loads are read for free. A finding there goes on this page.

## The order of the move

1. **Now: no 1.7 default.** No validation suite, nightly or Stage 6 visit runs on ArchBig or Steve1 while they are 1.7.
   Needs: the version guard of `RIMMANDRAKE_PROTECT_ONE_SIX_GAMES_STEAM_UPDATED_ARCHBIG`, so that the tick cannot
   choose a 1.7 game for a 1.6 test. Until it lands, a `pipe off game:<name>` on each 1.7 game must do that work.
   ArchBig has one (act ct_000588, L §Start the sitting). At 4:56 PM PST, `./pipe show` printed `Steve1: FREE`, and
   its only game line (`game:a OFF`) names Steve1's update in its reason text. Whether that line holds Steve1:
   UNMEASURED. See §Decisions, "Hold Steve1 from default tests now".
2. **Probe 0: the build reference folder.** Needs: one build on each machine. A fix, if owed, is one override in
   `winbuild.py` read from `game_paths`.
3. **His sitting on ArchBig, 2026-12-03.** Needs: nothing more. The sitting list loads (L §Start the sitting).
4. **The FlowWorks fix.** It builds and runs on both versions. Needs: the Conductor's call on the FlowWorks switch
   (§Decisions). Until then no 1.6 game reaches the fault, so the wait costs nothing on 1.6. On 1.7 the sitting list
   loads FlowWorks, so a dig near water in his sitting may meet the fault. [guess ~85%]
5. **Probes 1 to 3, then 4, then 5 to 7** (§Selective probes). Each FAIL files one fix for that mod, with its probe as
   the acceptance test. Needs: a free 1.7 game.
6. **The 1.6 games carry the pipeline.** ArchSmall and Steve2 stay on 1.6 for every test of each mod's current Design
   Version. **How long:** until that mod's current version passes his walk. The next version of each mod opens on 1.7.
   The reason: a version's bars were judged on one engine. A move of the engine in the middle of a version touches
   every live check of that version, and §After a change, only the checks that the change touches run again would then
   ask for all of them.
7. **A mod's next version opens on 1.7.** Its scope proposal names the move. Its first build reads its probe result
   and its tools. Needs: the tools of §4 that touch a 1.7 game, the version stamp on live rows (§7), and RimSage on 1.7
   (R §RimSage: the hosted index is 1.6).
8. **Last: the tools of §4 that only a 1.6 game reads.** They change when no 1.6 game is left. Nothing waits for them.

## Decisions

| decision | options | gain and cost | recommendation | whose |
|---|---|---|---|---|
| **Does ArchBig go back to 1.6 after his sitting?** | (a) back to 1.6 by the `version-1.6` branch; (b) stays 1.7 | (a) his walks stay on the engine that the pipeline tested, and the pipeline gets three 1.6 games; costs one Steam branch switch and a re-download. (b) he can look at 1.7 any time; costs one pipeline game | (a). Steve1 can carry the 1.7 probes. | The owner's. The Conductor gave this decision to him (note of 2:58 PM PST on `RIMMANDRAKE_PROTECT_ONE_SIX_GAMES_STEAM_UPDATED_ARCHBIG`). It is not one of his five acts (`design/RimMandrake/delegation_policy.md` §2). |
| **Hold Steve1 from default tests now** | (a) `./pipe off game:Steve1` until the version guard lands, with probes taken by hand; (b) rely on the line that stands | (a) no 1.6 test lands on a 1.7 game by default, as his rule asks; costs one command and one lift later. (b) no work; costs a chance that a suite goes red on 1.7 | (a), if `./pipe show` does not already hold Steve1 | The Conductor's. |
| **Does Steve1 go back to 1.6?** | (a) stays 1.7 as the probe game; (b) back to 1.6 | (a) the probes get a game that nobody looks at, with no hold to wait for; costs one pipeline game on SteveDesktop. (b) four 1.6 games if ArchBig also goes back; then the probes take ArchBig and wait for his holds | (a) | The owner's, after his sitting (brief of this item). Not one of his five acts. |
| **When does the pipeline move to 1.7?** | (a) at each mod's next Design Version; (b) all mods at one date; (c) only after the integration phase | (a) no current bar goes red, and the move follows the work; costs two engines in use for a while. (b) one engine sooner; costs a re-run of every live check of every current version, which his rule forbids by default. (c) the least work now; costs a later and larger move | (a) | The Conductor's. A version's scope is his hold, so each next version's scope page names the move, and he answers there. |
| **The FlowWorks fix before FlowWorks 0.2.0 starts?** | (a) land it now as a Tweak (`./tweak FlowWorks`); (b) land it in the first build card of 0.2.0 | (a) his 1.7 sitting and probe 4 do not meet the fault; a Tweak keeps the version, the stage and the walk state. Whether `./tweak` passes the FlowWorks switch (ct_000395): UNMEASURED. (b) keeps his word on the switch to the letter; the fault stays on 1.7 until then | (a), if the Tweak passes the switch. A Tweak does not start 0.2.0. | The Conductor's (ct_000395 records his word that 0.2.0 does not start; a Tweak starts no version). |
| **Cherry Picker on 1.7** | (a) keep it on every list, his ruling; probe 3 reads the cuts; (b) leave it off the 1.7 probe lists | (a) one def list on both engines, as he ruled; costs a probe result that may name Cherry Picker. (b) cleaner probes; breaks his ruling | (a). If probe 3 fails, bring him the reading: his ruling does not name a version. | The owner's ruling holds. A change of it is his. |
| **The build reference folder** (new finding) | (a) one override in `winbuild.py` from `game_paths`; (b) edit 87 build files | (a) one home, one test; (b) 87 edits that a new csproj can miss | (a), after probe 0 shows the fault | The Conductor's. A pipeline-tool fix, filed by the run that runs probe 0. |
| **The JawaBench instruments** (null-texture probe, TPS sampler) | (a) repair each one for 1.7 when a 1.7 test needs it; (b) repair now | (a) no work while the pipeline runs on 1.6; (b) work for an instrument that no 1.6 test misses | (a) | The Conductor's. |
| **The station sign text** (probe 2) | (a) repair in JawaBench for 1.7; (b) accept larger text | (a) walk captures stay readable; (b) titles run off the capture | (a), after probe 2 | The Conductor's. |
| **RimSage on 1.7** | (a) wait for the hosted index to move; (b) self-host a 1.7 index beside a 1.6 one (R §RimSage) | (a) no work, no date; (b) answers for 1.7 now; costs Bun, ripgrep and a new decompiler | (a) until a mod's next version opens on 1.7, then (b) if the hosted index is still 1.6 | The Conductor's. |

No decision on this page is one of his five acts.

## Offline simulation: yes or no, and why

This page proposes two pieces of pipeline machinery: the version stamp on live rows (§7), and the build reference
override (§Decisions). The version guard belongs to item `RIMMANDRAKE_PROTECT_ONE_SIX_GAMES_STEAM_UPDATED_ARCHBIG`.

- **Version stamp on live rows: yes.** It is a pure function of a `Version.txt` and a row. The real code runs against
  a fake install folder that holds a `Version.txt`, as `src/RimMandrake/Utils/fake_two_games.py` fakes a game. It
  covers a 1.6 row, a 1.7 row, a missing file and a row read for a bar of the other version.
- **Build reference override: no.** The question is which folder MSBuild resolves on a real machine. A fake folder
  would test our string, not MSBuild's choice. One real build on each machine (probe 0) is the test.

## What the sitting showed

The Conductor adds the owner's words from his sitting of 2026-12-03 on RimWorld 1.7 here.
