# WB-cause-RIMMANDRAKE-PORT-EVERY-MOD-SCENE-TO-LIBRARY-AND-RANGE-20261216-200514

State: working. 2 members, 0 closed. Ignition: REFUSED files-held (e00b930c64). Graffiti: claimed, design below, not built.

## Segment 1 (2026-12-16 12:10 PST)

At the start: `range_live.py check Ignition` REFUSED: rehearsal INCOMPLETE (range_rehearsal.json of a Codex run, ArchBig,
2026-12-15 night: dn_steady_works read 14921 s and ended 'SITE: range environment pins expired during the scene (0 s since
the previous driver call, 15010 s since the last renewal)'; in rehearse5 of 2026-12-15 02:18 PST it read in 736 s) and the
range fingerprint stale (shared range code changed). Live gate Ignition OPEN. `range_live.py check Graffiti` REFUSED: no
range.json (the whole port is owed). ArchBig and ArchSmall FREE at 12:11 PST.
Next: probe dn_steady_works alone (range_live.py rehearse Ignition --scene dn_steady_works --game <free>), then the full
rehearsal.

12:13-12:33 PST, Ignition: ArchSmall (down at the start) brought up on Ignition's small list (maturation.py game-repair,
modset_builder tier, game_instance launch). Probe `range_live.py rehearse Ignition --scene dn_steady_works --game ArchSmall`
(log /mnt/d/ClaudeWork/rimmandrake/scratch/ign_port_20261216/probe_sw.log): staged in 11.5 s, read 7 of 7 bars PASS in
569 s. One fault, SITE at restore, independent: two wild RM_Greentide grass plants on the fresh 203x203 diagnostic map
(tile 11578, RM_Greentide) at (170,71) and (152,89), both on sc_fire_orders' bare 40x80 Soil ground. Cause: the wild plant
spawner (WildPlantSpawner) seeds bare Soil; the calm profile blocks only WildAnimalSpawner. 14 Ignition members lay Soil.
Not fixed: no hit in rehearse5 or the night rehearsal of 2026-12-15 (28+ null runs, ArchBig); a generic block in the calm
profile (JawaBenchAwareness.EnsureWildPatch also patching WildPlantSpawner.WildPlantSpawnerTick) would stop wild plants
on every calm map, including scenes that read plant regrowth; decide only if the full rehearsal hits it again.
ArchSmall put back down with its list restored and released. ArchBig was down at 12:33 (its process ended before this run
took it); taken, deployed (game-repair), launched on Ignition's list.
12:38 PST: full rehearsal on ArchBig with --unprobed-ok (log .../ign_port_20261216/rehearse_big.log). It builds the range
fresh (RM_Range_Ignition_EMPTY 464x464 next to the green room, tile 34166 RM_TheRot).

Graffiti (not started; read only): 30 runs in 5 scenarios, modcheck chains with no START_MARK. Map-global parts the port
must solve: validation._site_start destroys all Filth map-wide; RM_GraffitiProof.BuildSite builds its 20x12 site at the
map centre and picks a colonist map-wide; Marks(map) and SOCIAL_PROOF.Marks read map-wide. Choices: (a) C# proof methods
take a site origin and a rect (a change to the passed 0.1.0 DLL); (b) every centre-site run LIVE_START (stage nothing, the
read stages live in one reserved bay at the map centre, runs in sequence), the WreckedMachines escape; (c) map slots
(range_maps.py) per scene. Template: src/RimMandrake/WreckedMachines/range_scenes.py on scene_modcheck.py.

12:44-13:31 PST: rehearsal on ArchBig (Ignition list + ExplosiveKnockback: range_live.range_mods needs Ignition,
ExplosiveKnockback, FlowWorks, MovingDunes, Pyrelands) COMPLETE, 13 scenes, 27/27 PASS, 0 faults. Published e91efece15;
closed at 77c06a7528 on the clone's check. WRONG: on the landed tree the check read REFUSED (fingerprint stale: e5b3b81054
12:28 and 05e294865f 12:58 of the Ignition walk-look fix runs changed scene.py, stage_map.py, Ignition/scenes/dense.py).
Reopened by a fail verify (31a83175cd). Lesson filed (range rehearsal current only against the tree it lands on).
13:39-14:27 PST: second rehearsal on ArchBig at 31a83175cd (big_cycle.sh) COMPLETE 27/27, 0 faults, published
f21be9db0e; stale again on landing: 323fd77f71 (13:40, run ELEVEN) changed scene.py. Run TWELVE started 14:22
(rm-gemini-job-1d69c8fe25ea4e14a6d7e7ac9c77ac03). Ignition refused files-held (e00b930c64), next act in that note:
after the walk-look series stops, bash /mnt/d/ClaudeWork/rimmandrake/scratch/ign_port_20261216/big_cycle.sh on a free
ArchBig (~50 min), publish range_rehearsal.json + range_saves.json, `range_live.py check Ignition` on the LANDED tree, close.
A filing about whole-file fingerprints (RIMMANDRAKE_KEEP_RANGE_REHEARSALS_THROUGH_UNRELATED_LIB_EDITS) was refused by the
set-down judge and resolved --not-worth-it (323fd77f71 runs inside scene.open, so a "parts the range runs" rule still
reads it as applying; the tension with §A valid measurement stands is named for the Conductor).
Games at 14:30 PST: ArchBig FREE (down, Ignition 17-mod list), ArchSmall held by the DirectSun walk-save run.
Context after the Ignition group: ~310k. Graffiti starts in a fresh segment.

## Graffiti design (2026-12-16 14:35 PST, segment 1; nothing built yet)

Facts (read): live plan 5 scenarios, 30 runs, 47 bars (design/concepts/Graffiti/version/live_plan.md); each run is a
modcheck chain in src/RimMandrake/Graffiti/scenes/dn_*.py named by test_table.json `command` ("bridge: <file> <chain>");
bars carry `decides` (run ids) as WreckedMachines'. No chain calls START_MARK yet; chains already build at t.anchor
(_prep_site sizes: 40 mostly; gallery 50; answer_wall, fight_giver, reread_clock 60; spree_wall 70).
Per run, the map-global parts (static scan, /mnt/d/ClaudeWork/rimmandrake/scratch/ign_port_20261216/graffiti_global_map.txt):
- bay-local already (no map-global call found): sc_spree_wall, sc_gallery, sc_scrub_protection, sc_sigil, sc_player_orders,
  sc_hostile_thought, sc_going_over, sc_pressure_points_read (the last five are thin chains: read their own helpers again).
- map-global: _site_start -> whole-map Filth destroy (most runs); RM_GraffitiSocialProof.Marks, RM_GraffitiStage.Who,
  RM_GraffitiProof.HeldExit/FarSideSetup/BuildSite (20x12 site at the MAP CENTRE, colonist picked map-wide),
  RM_GraffitiStage.Count/Pair/Colony; own save/load in sc_settings, H1_IDEO_RELOAD, sc_visit_orders, sc_marks_survive_reload.
- chains that are no run of the test table (delete after a grep of walk_stage.json, judge_look_scenes.json, selftests):
  auto_clean_protection_toggle_flips, forced_paint_job, mental_break_spree, raid_exit_tag_toggle_flips,
  scene_spree_corridor, viewer_reaction_toggle_flips. Also scenes/run_fresh_each.py (the fresh-map driver the range replaces).
Plan (WreckedMachines pattern, src/RimMandrake/WreckedMachines/range_scenes.py on src/RimMandrake/Utils/scene_modcheck.py):
1. range.json: the 5 scenarios as scenes (same runs, bars from test_table decides), disturbs none, sub-bay per run
   side = prep size + 8; module src/RimMandrake/Graffiti/range_scenes.py. Count before 5 scenarios / 30 runs.
2. validation._site_start: clean Filth in the run's confine rect (scene_modcheck confine_to), never the whole map, when
   the chain runs on the range; read helpers that call SOCIAL_PROOF.Marks filter to the run's rect in Python.
3. START_MARK(t, sid) at the end of each bay-local chain's staging.
4. Runs whose start needs the map-centre proof site or the map's colony (HeldExit, FarSideSetup, BuildSite, STAGE.Colony)
   and runs with their own save/load: LIVE_START (stage nothing, start placed in the read); first try them in their sub-bay;
   where the C# site must sit at the map centre, OFF_RANGE on the home map (scene_modcheck go_away), as WreckedMachines'
   two placement runs. Owed to Graffiti's next version (append to design/concepts/Graffiti/version/next_version/README.md):
   the C# proof methods take a site origin and a rect, so those runs come back into bays.
5. Range map has no quicktest colonists: helpers that hold "the quicktest's colonists" must read none as fine.
6. selftest beside the adapter (template src/RimMandrake/WreckedMachines/selftest_wm_range.py); test_table commands ->
   range_live.py visit Graffiti --scene <scenario>; narrow exercises.json; red runs recorded (maturation.py red-seen).
7. Rehearse (range_live.py rehearse Graffiti --game <free>) and iterate on each FAIL/UNMEASURED, as the WreckedMachines bundle.

## Graffiti segment (2026-12-16 15:00-16:30 PST, segment 2)

- Offline port landed 0f7ae1c04b: range.json (5 scenes = the 5 scenarios, 30 runs; scene count 5 before and after), adapter `src/RimMandrake/Graffiti/range_scenes.py`, `selftest_graffiti_range.py` (red on two plants, green on the real plan). Two runs stage in bays (sc_spree_wall, sc_gallery); 28 run LIVE_START/OFF_RANGE on the green room until a C# site-origin change (next_version/README.md).
- Fresh read of 0f7ae1c04b: PASS on range_scenes.py; TEST GAP on the selftest, repaired by the reader at e41d106631 (landed).
- Live gate was REFUSED on stage-check rule cast_random (validation._spree_lanes spawned painters without the fixed cast); fixed and landed 30660a2dd4; stage check GREEN, live gate OPEN.
- Steve1 refuses a rehearsal driven from Archmagi (GAME_HELD: driven through its own test lane); use ArchBig/ArchSmall.
- `maturation.py game-repair` deploys but does not set the list: set the tier with `modset_builder.py --tier graffiti_solo --apply` with the game down. Script: `D:\ClaudeWork\rimmandrake\scratch\graffiti_port_20261216\big_cycle2.sh`.
- Rehearsal on ArchBig began 15:33 PST (waitalive job gr_big_cycle2). NEXT: on COMPLETE, publish range_rehearsal.json and range_saves.json, read `range_live.py check Graffiti` on the landed tree, then close.
- Ignition: still refused files-held; NEXT as in segment 1 (big_cycle.sh on a free ArchBig after the walk-look series).
