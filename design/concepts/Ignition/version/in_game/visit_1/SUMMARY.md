# Ignition 0.2.0 — in-game acceptance, visit 1

Driver: RIMMANDRAKE_DRIVE_IGNITION_IN_GAME_VISIT_ONE_RUN_TWO (BENCH, detached), game ArchBig, small list (17 mods, all five DLC).

## Progress
- 2026-12-11 ~7:25 AM PST: skeleton written, bridge on ArchBig taken; deploy and first scene next.

- 07:46 AM PST: first pass so far on ArchBig, small list 17 mods: sc_turning_wind PASS 41/41, sc_fire_edge PASS 28/28, sc_embers PASS 19/19, sc_fire_weather PASS 25/25, sc_ash_storm FAIL 9/11 (sweep_A, sweep_B: mound gone, stack not loose), sc_each_effect_once REFUSED MOD_NOT_LOADED ExplosiveKnockback (runs last on the joint list). Dense-map scenes next.
- 08:42 AM PST: FlowWorks d731e5c3289 landed at 07:32 mid-visit; dn_turn_north refused WRONG_BUILD; game-repair redeployed FlowWorks and restarted ArchBig (Ignition hash unchanged). Rows written for 22 of 23 checks: 19 PASS; FAIL sc_fan (carrier_RotStink: no RotStink outside at +600), sc_blast (soot_on_pawns: muffalo read 0), sc_ash_storm (sweep_A/B: stack not loose on its own cell). sc_settings PASS 16/16. Owed sc_air_and_escape: removed from the table by aa666b93b42 (rows repeated sc_black and sc_whole_fire, both PASS here). Next: sc_each_effect_once on the list with ExplosiveKnockback, then diagnosis of the three FAILs.

## Exit
```
ingame_rows: {}
strange_open: 0
savegame: none yet
exit_met: false
```
