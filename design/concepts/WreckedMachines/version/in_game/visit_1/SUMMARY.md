# WreckedMachines 0.1.0: in-game visit 1 (run two)

Driver: the detached run of RIMMANDRAKE_DRIVE_WRECKEDMACHINES_IN_GAME_VISIT_ONE_RUN_TWO, seat BENCH, game ArchBig, 2026-12-12 23:45 to 2026-12-13 02:05 PST.
Mod: deployed mod_sha a2f0a53bf9, unchanged in the visit (no mod fault found, so no mod fix was needed).
Lists: wreckedmachines_solo (22 mods, all five DLC); the tier checks used their own tiers (wreckedmachines_cannery, wreckedmachines_no_research_reinvented, wreckedmachines_old_save_maker for the maker). ArchBig was left on wreckedmachines_solo.

## What ran

The 27 rows of 04:33-05:48 on 2026-12-12 came from the Steve1 test lane. They are COULD NOT LOOK and count nothing, because the chain jobs ran on modcheck's own list and not on a tier list. Every check ran again here. Each row is in `rows.jsonl` and has a compact evidence extract in `evidence/`.

- **PASS, 24 of 27 [measured]:** sc_menu_and_research, sc_no_handouts, sc_levels_under_settings, sc_forge_plasteel, sc_cell_and_emanator, sc_switch_machine_off, sc_every_machine_onboarded, sc_all_switches_off, sc_carry_wreck_home, sc_repair_on_machine, sc_repair_cancelled (newest run; an UNRESOLVED run holds it, below), sc_uninstall_during_repair, sc_component_gate, sc_repair_needs_ground, sc_levels_do_their_work, sc_study_opens_first_project, sc_second_study, sc_ruin_holds_wrecks, sc_rare_wreck_ordinary_map, sc_caravan_wreck_home, sc_cannery_tier, sc_study_without_research_reinvented, sc_old_save, sc_marks_agree.
- **UNMEASURED, 3:** sc_three_looks_rows (the fresh judge's reading is owed), sc_whole_journey and sc_whole_second_order (their start save is not made).
- **FAIL of the mod: none.**

## What failed and what was done

- **Shared anchor (APPARATUS FAULT, no class).** Seven chains ran in one modcheck batch on one map at one anchor, and each tripped on what the chains before it had built. Run alone on a fresh debug map, each one passed. Lesson filed: `infrastructure/state/lessons/20261213T084905Z-BENCH-modcheck-run-several-wreckedmachines-scene-chains.md`.
- **Driver preconditions (APPARATUS FAULT, no class).** These are the preconditions the quiet range stages and the modcheck route does not:
  - sc_three_looks_rows needs daylight. The driver advanced the clock to 10:00.
  - sc_all_switches_off needs every machine line off. The driver switched the lines off and on as `range_scenes._lines_off` does.
- **sc_marks_agree: scene wrong (SITE and HARNESS), repaired in d066b733a2.**
  - The scene's own power cell was never on the smelter's net. The smelter ran on sc_forge_plasteel's leftover conduits.
  - The control's cut destroyed 0 things, because it passed no `categories=Building`.
  - The base game never writes "no power" in a machine's text, so the text read was blind in both directions.
  - The repair clears the scene's own ground, lays the conduits first, cuts the cell as a Building, and reads `CompPowerTrader.PowerOn`, which is the condition under which the no-power mark is drawn. It waits for a fed consumer to switch on.
  - Planted fault (`forcePowerOn` on the cut smelter): FAIL. Real build: PASS.
- **sc_old_save: the maker's save was wrong (SITE), and the scene had a TypeError (HARNESS), both repaired in d066b733a2.**
  - The maker built the machines before the conduit row, so the emanator's power parent was a power cell. Every load of that save read the emanator unconnected, with this mod and without it; the control load on the maker tier read the same, with a byte-identical def. The repair lays the conduits first, and the remade save reloads connected.
  - The scene added a list to a tuple (`ERROR_NEEDLES + LOAD_ERROR_NEEDLES`).
  - Planted fault (a FlowWorks error type added as a needle): FAIL. Real build: PASS.
- **Pipeline defect, fixed in d066b733a2.** The modcheck runner refused the maker chain (`make_old_save`) on its own tier ("not loaded: mandrake.rm.wreckedmachines").
  - The fix adds `suite.chain(without_mod=True)` and `runner.keep_want`. Test: `selftest_keep_without_mod.py`, red before the fix, green after.
  - The fresh read (sealed) found a TEST GAP in that selftest and repaired it in ed4d899b0a (it now tests the runner wiring and a mixed-case own id); suite.py PASS. The read's records are in `/mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/d066b733a2c6351b2cf7f5f159f43ecb8162dd1a/`.
- **build_state.md was stale.** The judge look refused because the page was older than a0c86e7188 (Breakdownable added on the processing levels). The page was read against that diff and published in 74b6390a59; no row changed state.
- **red-seen:** `maturation.py red-seen` refuses a plant inside the test file itself. The planted readings of the two repaired live checks are recorded on their PASS rows instead (`repair.planted`, with the patches in `evidence/plants/`).

## Owed cases, one by one

- **Blind challenge, lane 1, UNSETTLED.** Each now has a live row:
  - inv_alloy_forge_gates: sc_forge_plasteel PASS.
  - inv_ancient_component: sc_component_gate PASS.
  - inv_ancient_component_source: sc_ruin_holds_wrecks, sc_no_handouts and sc_rare_wreck_ordinary_map PASS.
  - inv_grade_changed_signal: sc_repair_on_machine PASS.
  - inv_study_the_wreck: sc_study_opens_first_project, sc_second_study and sc_study_without_research_reinvented PASS.
  - inv_wreck_found_in_world: sc_ruin_holds_wrecks, sc_rare_wreck_ordinary_map and sc_caravan_wreck_home PASS.
  - last_repair_needs_component: sc_component_gate, sc_ruin_holds_wrecks and sc_no_handouts PASS.
  - switch_gives_machine_back: sc_switch_machine_off, sc_all_switches_off and sc_forge_plasteel PASS.
  - wreck_is_found: sc_ruin_holds_wrecks and sc_rare_wreck_ordinary_map PASS.
  - whole_journey: sc_whole_journey and sc_whole_second_order UNMEASURED (no start save).
- **Road back, UNRUN.** Each was run:
  - sc_ruin_holds_wrecks, sc_rare_wreck_ordinary_map, sc_no_handouts, sc_switch_machine_off, sc_all_switches_off, sc_every_machine_onboarded and sc_carry_wreck_home: PASS.
  - sc_old_save: PASS after the maker ran with the runner fix.
- **Earlier unclassed run.** The 2026-11-27 sc_levels_do_their_work row (early_rows.jsonl line 6, UNRESOLVED) is left as it stands, with a CLASS OWED note on the item that gives the evidence for each cause.

## Open

- **sc_repair_cancelled.** One fresh-map run read UNRESOLVED: the fourth, uncancelled repair never got material and stayed Wrecked for 3 days. A hunt is open and four later fresh-map runs passed. A CLASS OWED note gives the evidence for each cause. That run holds the check's PASS until it is classed.
- **sc_three_looks_rows.** The judge look is STOPPED by capacity: Archmagi's load is over its line, and SteveDesktop has no free Claude slots. Re-stage, then run the look:

  1. Give the game a fresh debug map: `rimworld/go_to_main_menu`, then `start_debug_game_ready`.
  2. Advance the clock to 10:00.
  3. Run `MODCHECK_KEEP_MODLIST=1 python.exe src/RimMandrake/Utils/modcheck/cli.py run WreckedMachines --chains scene_three_looks_rows`.
  4. Run `python3 src/RimMandrake/rimflow/judge_beside.py look WreckedMachines live_game --sha 74b6390a5927e65a32792dfb5257df55ceaf60e8 --scene sc_three_looks_rows --game ArchBig`.

  The decision rule, written before the look, is in `version/judge_look_scenes.json`.
- **sc_whole_journey and sc_whole_second_order.** They need the start save `wm_whole_journey_start`, made by play:
  1. Found a colony with `jawa/colony_found` on a ruin tile, chosen with `validation._tiles(ruin=True)`.
  2. Regenerate until a Wrecked smelter, a Wrecked power cell and an Ancient Component lie in ruin rooms.
  3. Move the colonists there, as steps 5 and 6 of `modcheck/biome_site.py` do.
  4. Save.
- **The labelled walk savegame** is not made.

## Strange things

There are four entries in `strange.jsonl`:

- FlowWorks load errors: filed as RIMMANDRAKE_MARK_FLOWWORKS_MATERIAL_CLASSES_STATIC_LOADED.
- Two colonist deaths on the long-used modcheck map: explained.
- Natural slate at the anchor of the debug maps: explained.
- A FlowWorks dehydrated horse: explained.

None is left open.

## Exit
```
ingame_rows: {sc_old_save: pass, sc_menu_and_research: pass, sc_no_handouts: pass, sc_ruin_holds_wrecks: pass, sc_rare_wreck_ordinary_map: pass, sc_carry_wreck_home: pass, sc_study_opens_first_project: pass, sc_second_study: pass, sc_repair_on_machine: pass, sc_repair_cancelled: unmeasured, sc_levels_do_their_work: pass, sc_levels_under_settings: pass, sc_forge_plasteel: pass, sc_cell_and_emanator: pass, sc_component_gate: pass, sc_three_looks_rows: unmeasured, sc_marks_agree: pass, sc_switch_machine_off: pass, sc_all_switches_off: pass, sc_whole_journey: unmeasured, sc_whole_second_order: unmeasured, sc_uninstall_during_repair: pass, sc_repair_needs_ground: pass, sc_study_without_research_reinvented: pass, sc_cannery_tier: pass, sc_every_machine_onboarded: pass, sc_caravan_wreck_home: pass}
strange_open: 0
savegame: none
exit_met: false
```
