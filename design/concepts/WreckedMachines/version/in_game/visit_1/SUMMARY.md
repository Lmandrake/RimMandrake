# WreckedMachines 0.1.0 — in-game visit 1 (run two)

Driver: detached run RIMMANDRAKE_DRIVE_WRECKEDMACHINES_IN_GAME_VISIT_ONE_RUN_TWO, seat BENCH, game ArchBig, tier wreckedmachines_solo (22 mods, all five DLC), deployed mod_sha a2f0a53bf9.

## Progress
- 2026-12-12 23:45 PST: precondition `in_game 0.1.0` holds; item claimed; ArchBig bridge taken; list swapped; game-repair ok (nothing to deploy).
- The 27 rows from 04:33-05:48 are testq rows from Steve1 (COULD NOT LOOK: chain jobs ran on modcheck's own list); they count nothing. Every check runs here.
- PASS so far: sc_menu_and_research, sc_no_handouts, sc_levels_under_settings, sc_forge_plasteel, sc_cell_and_emanator, sc_switch_machine_off, sc_every_machine_onboarded, sc_all_switches_off.
- sc_marks_agree: APPARATUS FAULT, class SITE (scene wrong: its own cell was never on the smelter's net; the smelter ran on sc_forge_plasteel's leftover net on the shared anchor; the control's destroy_batch destroyed 0). Repair after the pass.
- sc_three_looks_rows: captures taken; the fresh judge's reading is owed (re-stage after the pass).
- A colonist died (blood loss, a cut) during the driver's 29,904-tick daylight advance on the long-used modcheck map; modcheck's ensure_live_colony gave a fresh debug map. Lesson: advance on a fresh map, never on one with ten hours of scene leftovers.

## Exit
```
ingame_rows: {}
strange_open: 0
savegame: none yet
exit_met: false
```
