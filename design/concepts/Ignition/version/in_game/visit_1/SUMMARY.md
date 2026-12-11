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

## Exit
```
ingame_rows: {}
strange_open: 0
savegame: none yet
exit_met: false
```
