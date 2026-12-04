# The 1.7 probes: results

Item `RIMMANDRAKE_EXPLORE_MODS_ON_ONE_SEVEN_PAST_ONE_MOD_RULE_JUDICIOUSLY`. The probes are the probe table of
`strategy.md` beside this page. The run used the owner's permission of 2026-12-03, about 5:30 PM PST: *"You have
permission to override only-one-mod in order to explore the mods vs. 1.7 needs. Be judicious."* All probes ran on
Steve1, which runs RimWorld 1.7.5028 rev893 on SteveDesktop (96 DPI, Prefs uiScale 1, window 1600x900). The run
changed no mod file, no def and no mod DLL. Today's mod files from origin/main were deployed to Steve1 only. The
captures, the readings and the scripts are in `probes/` beside this page. The scripts' output folder is
`D:\ClaudeWork\scratch\rm17probes` on SteveDesktop.

## The loads

- **Load 1** (2026-12-03, last start 6:37 PM PST). The list is the 16-mod tier
  `joint__mods__owlchemist_cherrypicker__mandrake_rm_biomes__mandrake_rm_hugethings__mandrake_rm_luminouspigment__mandrake_rm_flowworks__gimmesomeslack_walk`.
  The save `GSS_030_WALK_17PROBE_NODBH` is a copy of the walk save `GSS_030_WALK_REBUILT_20261201_074844` from ArchBig,
  with Dubs Bad Hygiene's `Area_WaterClean` node removed.
  - The full Gimme Some Slack walk list does not fit on Steve1. Steve1 lacks Dubs Bad Hygiene, the ritual seats and
    chemfuel, and the tier name has a cap of 160 characters.
  - Startup logs 1 ERROR (TruffleMole texture, as on 1.6). Every Harmony self-report reads `missing 0`.
  - The save load logs about 120 ERROR lines. Each one is a class of a mod that is not in the list (Dubs Bad Hygiene
    needs, map and game components). These lines are not 1.7 faults.
- **Load 2** (2026-12-03, started 6:52 PM PST, bridge up after 60 s). The list is the 19-mod tier
  `mods__owlchemist_cherrypicker__mandrake_rm_biomes__mandrake_rm_hugethings__mandrake_rm_explosiveknockback__mandrake_rm_wreckedmachines`.
  The builder added Vanilla Expanded Framework, VFE Factory, FlowWorks, Luminous Pigment, Gimme Some Slack and the
  advanced-zoom mod. The map is the vanilla quicktest map.
  - The joint small list (`small_list.py check-joint Pyrelands ExplosiveKnockback WreckedMachines`) is refused on
    Steve1, because seven Workshop mods are not installed there.
  - Startup logs 1 ERROR (TruffleMole) and every Harmony self-report reads `missing 0`.
  - Every Pyrelands rule logs `armed`.
  - JawaBench's TPS sampler disables itself (`Profiler.GetAllocatedMemoryForGraphicsDriver` is gone). `strategy.md`
    already names this.
  - FlowWorks logs `Tried to get CurKindLifeStage from humanlike pawn` once, from `RM_Swim.ProfileOf`. 1.6 logs the
    same line (`design/specs/2026-12-03-rimworld-1-7-first-load/readings.md`, "as 1.6"). It is not a 1.7 finding.

## Results

| probe | mod | reading | verdict | evidence | game, load |
|---|---|---|---|---|---|
| 0 | WreckedMachines (the build) | Archmagi: BUILT. `Assembly-CSharp` comes from `D:\ClaudeWork\rimmandrake\instances\b\game\RimWorldWin64_Data\Managed` (1.6.4871) and the Workshop DLLs from C: 1.6. SteveDesktop: first CS0246 (PipeSystem, VFE Factory: `$(WorkshopRoot)` named Steam's C: Workshop folder, which SteveDesktop lacks). After the props repair (`WORKSHOP_ROOT_WITHOUT_C_STEAM` in `src/Directory.Build.props`, test `t_a_build_without_a_c_workshop_finds_the_workshop_mods_of_the_expected_version`), SteveDesktop also reads BUILT, with every reference on a 1.6 path. No rebuilt DLL was committed. | PASS (after the repair on SteveDesktop) | `p0_*_build*.log` in the scratch folder; `design/specs/2026-12-03-game-version-guard/boundary.md` | no game |
| 1 | Gimme Some Slack (ground cords) | With `lod` off and the camera close (rootSize 9), station 1 still draws flat dark cords, so the LOD theory is out. The station 15 close capture shows shading across the width of a cord and none along its length, which fits the texture-repeat theory [guess ~70%]. No bridge tool draws a quad with chosen `u`, so the `u` 0..1 against 0..4 test did not run. | FAIL | `probes/captures/p1_steve1_station1_lod_off_close.jpg`, `p1_steve1_station15_close_cord.jpg`, against `p1p2_ref16_station1_walk.jpg` (1.6) | Steve1, load 1 |
| 2 | JawaBench (station sign text) | "live end / dead end" measures 118 x 10 px on Steve1 (1.7, 96 DPI, uiScale 1). On ArchBig 1.7 at native pixels it measures 179 x 15 px (uiScale 0.75, Windows 200%). The ratio is 1.52 = 0.75 x 2, so 1.7 multiplies the UI scale by the system scale (Prefs `scaleRelativeToSystem`, default True). The whole UI grows by the same factor (the bottom bar and the dev palette too), so this is not a JawaBench fault. On Steve1 the sign height (10 px) equals the 1.6 reference capture's (10 px). The larger text on ArchBig goes away with `scaleRelativeToSystem` False, or with uiScale 0.375 [guess ~85%: not tried, because ArchBig is the owner's tonight]. | PASS (no mod fault; the cause is a game setting) | `probes/captures/p1p2_steve1_station1_full_rs12.jpg`, `p2_archbig17_station1_native_crop.jpg` | Steve1, load 1; ArchBig capture of 2026-12-03 |
| 3 | Cherry Picker | `Apparel_GasMask` is a cut def: `tradeability` None, `thingCategories` empty, MarketValue 0, and the log names it among 349 removals. The control `Apparel_VacsuitHelmet` is whole (`tradeability` All, ArmorHeadgear). Cherry Picker leaves a cut ThingDef in the database. The old reading on `strategy.md` ("absent from DefDatabase") was wrong and is corrected there. | PASS | `probes/captures/getdef_Apparel_GasMask.json`, `getdef_Apparel_VacsuitHelmet.json` | Steve1, load 1 |
| 4 | FlowWorks (swim copy) | `DeepCount current`, then `set_terrain` (3,3) to WaterDeep, then `DeepCount` throws `MissingMethodException: Method not found: 'Void Unity.Collections.NativeArray`1..ctor(Unity.Collections.NativeArray`1<!0>, Unity.Collections.Allocator)'` at JIT of `RM_SwimPathing.Patch`. `PatchBuilds` stays 0. | FAIL (as predicted) | `probes/captures/swim_probe.json`; script `probes/load1_swim.py` | Steve1, load 1 |
| 4b | FlowWorks (submerge draw) | A colonist spawned in a 7x7 WaterDeep pool draws only the head and hair nodes. A colonist on dry ground beside it draws body, shirt, head and hair. 1.6 may hide the body itself in deep water, so this does not tell FlowWorks' cut from the game's own. The pit cut under liquid was not staged. | PASS (the look); pit cut UNRUN | `probes/captures/p4b_submerge_wet_and_dry.jpg`, `rnodes_Human39855.json` (wet), `rnodes_Human39858.json` (dry) | Steve1, load 1 |
| 5 | Pyrelands (plants, sand label) | The `Plant.Print` transpiler logs `armed (1+2 reads swapped)`. The ember grass, scorch-fruit pod and dead ember grass draw with their own art beside vanilla grass on a cleared patch. `PyrelandsAsh.LabelSitesPatched` reads 3, and no sand-label error is in the log. The ash overlay on grass, and the "Ash" hover text, act only on an ash map, which was not loaded. | PASS (plants, patch sites); ash overlay and hover text UNRUN | `probes/captures/p5_pyrelands_plants.jpg`, `load2_plants.json`; script `probes/load2_plants.py` | Steve1, load 2 |
| 6 | ExplosiveKnockback | A Bomb blast (radius 2.9) at (122,104), 2 cells from a colonist at (124,104). After 180 ticks: `RM_KnockbackJournal.Launches` 1, `ItemMoves` 2. The colonist lies at (125,104), away from the blast, drawn on the cell (offset 0, not moving), with `RM_KnockbackSoot`. No exception names the mod. | PASS | `probes/captures/load2_probes.json`, `load2_ek_more.json`, `p6p7_wrecks_and_blast.jpg` | Steve1, load 2 |
| 7 | WreckedMachines | `RM_WM_Autofarmer_Wrecked` and `RM_WM_AutomatedSmelter_Wrecked` spawn and draw with their own wrecked graphics. Harmony reports patched 5, missing 0. | PASS | `probes/captures/p6p7_wrecks_and_blast.jpg` | Steve1, load 2 |
| 8 | Ignition | Done before this run (`strategy.md`). | not in this run | none | ArchBig |
| 9 | Graffiti (held) | Skipped: held by the owner. | UNRUN | none | none |
| 10 | LeaningScrub (held) | Skipped: held by the owner. | UNRUN | none | none |

## Tickets

- `RIMMANDRAKE_FIX_GIMMESOMESLACK_GROUND_CORDS_FLAT_ON_ONE_SEVEN` (new; probe 1 is its acceptance test).
- `RIMMANDRAKE_FIX_FLOWWORKS_SWIM_COPY_FOR_ONE_SEVEN` (already open; probe 4 is now its live acceptance test, in its note
  of 2026-12-03 6:33 PM PST).

## Traps met on the way

- 1.7 opens a native task dialog for an outdated NVIDIA driver (560.94 on SteveDesktop) before the first frame. The game
  waits on it, and a launch waits on the game. Answer "No" with `TDM_CLICK_BUTTON` (`probes/dlg_tdm.ps1`). The game then
  writes `Config/DriverWarningDismissed.txt`. A lesson is filed.
- A save whose list lacks a mod that owns an `Area` subclass loads with no map drawing on 1.7:
  `Map.FinalizeLoading` fails, the MapDrawer is never built, and every frame throws an NRE. The fix was a save copy
  without that area node.
- The first bridge capture after a save load on 1.7 can be one flat colour. Take a warm-up capture first.
- On SteveDesktop, `game_instance.py launch` prints `COULD NOT LOOK at the list Steve1 will load
  (C:\Users\Mandrake\A...)`. It reads Archmagi's user folder, not `sjlewis`'s. The launch itself is right.
- `rimworld/start_debug_game_ready` runs past the bridge client's 30 s call limit on 1.7. The client reports a
  timeout, but the map does start. Read `get_camera_state` after it.
