# Ignition 0.2.0 — in-game acceptance, visit 1

Driver: RIMMANDRAKE_DRIVE_IGNITION_IN_GAME_VISIT_ONE_RUN_TWO (BENCH, detached), game ArchBig, small list (17 mods, all five DLC).

## Progress
- 2026-12-11 ~7:25 AM PST: skeleton written, bridge on ArchBig taken; deploy and first scene next.

- 07:46 AM PST: first pass so far on ArchBig, small list 17 mods: sc_turning_wind PASS 41/41, sc_fire_edge PASS 28/28, sc_embers PASS 19/19, sc_fire_weather PASS 25/25, sc_ash_storm FAIL 9/11 (sweep_A, sweep_B: mound gone, stack not loose), sc_each_effect_once REFUSED MOD_NOT_LOADED ExplosiveKnockback (runs last on the joint list). Dense-map scenes next.
- 08:42 AM PST: FlowWorks d731e5c3289 landed at 07:32 mid-visit; dn_turn_north refused WRONG_BUILD; game-repair redeployed FlowWorks and restarted ArchBig (Ignition hash unchanged). Rows written for 22 of 23 checks: 19 PASS; FAIL sc_fan (carrier_RotStink: no RotStink outside at +600), sc_blast (soot_on_pawns: muffalo read 0), sc_ash_storm (sweep_A/B: stack not loose on its own cell). sc_settings PASS 16/16. Owed sc_air_and_escape: removed from the table by aa666b93b42 (rows repeated sc_black and sc_whole_fire, both PASS here). Next: sc_each_effect_once on the list with ExplosiveKnockback, then diagnosis of the three FAILs.
- 08:53 AM PST: sc_each_effect_once on the joint tier: one_blast_smoke unread (ModuleNotFoundError fcntl: the handoff guard module imported under Windows python.exe). HARNESS repair 50ec06686c4 (a stand-in fcntl during the load; test red on parent, green on repair); rerun PASS 4/4.
- 09:10 AM PST: diagnosis by experiment of the three FAILs (Transient diagnostic wrappers, EXPLORED runs that count for no bar):
  - sc_ash_storm sweep_A/B, class HARNESS: after each sweep the same ThingID, same count, spawned, lay one cell east of its own cell (Thing_BuriedCache.Reveal drops Near while the cache stands on the cell); the check read radius 0, sc_ash reads radius 1. Repair: radius 1.
  - sc_blast soot_on_pawns, class HARNESS: alone the muffalo stood still and read sooted (RM_IgnitionSoot hediff on it, field 83453); in the dense run it walked (13,11)->(14,12) after the blast and the pawnSoot field, indexed by each pawn's cell at its last refresh, read 0 at the new cell. Repair: read each pawn's own hediffs.
  - sc_fan carrier_RotStink, class HARNESS: alone RotStink reached the outside cell at +600 (0.078; far cell 0.12 at +450); in the dense run 0 at +600 with 0.055 still at the far cell: one sample read an arrival race. Repair: carrier outlet samples at +600, +900, +1200 (pass at one with no other kind there).

- 09:31 AM PST: reruns on the repaired checks (b5064f70958), ArchBig small list: sc_ash_storm PASS 11/11, sc_fan PASS 28/28, sc_blast PASS 24/24 (sc_hot_wall, sc_fire_orders PASS again). Planted runs (`--plant <feature>_off`): each repaired check FAIL (ash_storm storm_on/mound_A/mound_B; blast soot_on_pawns [0, 0]; fan carrier_RotStink and carrier_DeadlifeDust at all three samples). red-seen recorded for T_SCENE_DECISIONS (selftest_ignition_scenes.py edited).
- 09:34 to 10:16 AM PST: the walk rebuild's load showed a MOD fault (below); fixed in the sitting (e69a7497a6, ab1548e8d59) and the walk staged READY on the fixed build.
- 10:29 AM PST: sc_each_effect_once rerun on the joint tier on DLL ab1548e8d59 (named by rerun_relation.py): PASS 4/4.

## What ran
Every scenario of the live plan ran once on ArchBig (RimWorld 1.7.5028 rev893): 12 dense scenarios (dn_*.py) and sc_settings on the Ignition small list (17 mods, all five DLC, tier mods__mandrake_rm_ignition__mandrake_rm_biomes__ray1203_simplecamerasetting__void_charactereditor); sc_each_effect_once on its test-table joint tier (+ Explosive Knockback, 18 mods). Mid-visit, FlowWorks d731e5c3289 landed (07:32) and game-repair redeployed it (Ignition's hash unchanged).

## Failed lines and what was done
- sc_each_effect_once (UNMEASURED, HARNESS): one_blast_smoke unread, ModuleNotFoundError fcntl (Explosive Knockback's guard module loaded under Windows python.exe). Repaired 50ec06686c4; planted: the scene's 5 plants FAIL offline and the repair reverted turns T_SCENE_DECISIONS red; real build PASS 4/4 (twice).
- sc_ash_storm (FAIL, HARNESS): sweep_A/B read the recovered stack at radius 0; it lies one cell over (same ThingID and count, diagnosed live). Repaired b5064f70958 (radius 1, as sc_ash).
- sc_blast (FAIL, HARNESS): soot_on_pawns read the pawnSoot surface field at the muffalo's new cell after it walked; the field is indexed by the pawn's cell at its last refresh. Repaired b5064f70958 (each pawn's RM_IgnitionSoot hediff).
- sc_fan (FAIL, HARNESS): carrier_RotStink read one sample at +600 while RotStink arrives at about +600 (diagnosed live). Repaired b5064f70958 (samples +600/+900/+1200), two new plants.
- MOD fault found beyond the checks (strange.jsonl): older saves (the dev-start world saves, the stage maps) logged Can't load abstract class Verse.MapComponent for three map components removed by handoffs to Ignition. Fixed e69a7497a6 + ab1548e8d59 (BackCompatibility postfix to an inert RM_RetiredMapComponent in Game/RM_IgnitionSave.cs, declared by no check); before/after test selftest_retired_classes_load.py (red on the parent, green on the fix); live: the walk load red at 09:34 and 09:57, clean at 10:15. Its fresh reader is owed (fix_reviews.jsonl is the steward's).

## Owed cases
- sc_air_and_escape (unrun.jsonl, RIMMANDRAKE_AUTOBUILD_IGNITION_EIGHTEEN_BARS_LEFT): the command prints unknown scene (rc 2); commit aa666b93b42 removed the check because its rows repeated sc_black and sc_whole_fire; both PASS this visit. Row written (UNMEASURED, COULD NOT LOOK, removed_by aa666b93b42); not one of the 23.
- sc_foam_path_through_fire, sc_fire_sense, sc_incoming_fire_upwind, sc_fire_start_mark, sc_ash_storm, sc_each_effect_once, sc_blast (unrun.jsonl, RIMMANDRAKE_AUTOBUILD_IGNITION_TEN_BARS_LEFT): each ran; each PASS (sc_ash_storm, sc_blast, sc_each_effect_once after their HARNESS repairs).
- Blind challenge: no cycle on record.

## Strange things
4 rows: 2 explained (the load fault, fixed; the ash stacks beside their cells), 2 filed as RIMMANDRAKE_JUDGE_IGNITION_TAR_SMOKE_BLOBS_AND_STRAIGHT_TONE_BANDS (opaque hard-edged tar smoke; straight tone bands and a seam).

## The labelled savegame
`C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\IGNITION_0.2.0_VISIT1_WALK_SIGNED.rws` (ArchBig, small tier, Ignition DLL ab1548e8d59): the walk_stage.json stations at +603 (W1 Whole fire, W2 Plumes, W3 Ash, W4 Red sky), sign books with look labels (all four 'changed since your last look'; look_cells/IGNITION_0.2.0_VISIT1_WALK_SIGNED.json), walk_twins check ok (0 aftermath). Early look: EarlyLook_Ignition_0.2.0.rws, the same map (early_look_grid_key.md). Saves backed up first to D:\ClaudeWork\backups\saves_ignition_visit1_20261211T0932.

## Exit
```
ingame_rows: {sc_turning_wind: pass, sc_fire_edge: pass, sc_embers: pass, sc_fire_weather: pass, sc_fire_orders: pass, sc_hot_wall: pass, sc_plumes: pass, sc_shelter: pass, sc_breathing: pass, sc_cover: pass, sc_fan: pass, sc_blast: pass, sc_ash: pass, sc_black: pass, sc_red_sun: pass, sc_shimmer: pass, sc_settings: pass, sc_each_effect_once: pass, sc_foam_path_through_fire: pass, sc_fire_sense: pass, sc_incoming_fire_upwind: pass, sc_ash_storm: pass, sc_fire_start_mark: pass}
strange_open: 0
savegame: C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\IGNITION_0.2.0_VISIT1_WALK_SIGNED.rws
exit_met: true
```
