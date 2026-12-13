# WreckedMachines 0.1.0: in-game visit 1 (run two, and its continuation)

Driver: the detached runs of RIMMANDRAKE_DRIVE_WRECKEDMACHINES_IN_GAME_VISIT_ONE_RUN_TWO, seat BENCH, game ArchBig. The first run (2026-12-12 23:45 to 2026-12-13 02:05 PST) ran every check once on build a2f0a53bf9; its record is in git (7a6f6a00ff). The continuation (02:11 to about 10:20 PST) is summarised here.
Build: the mod changed twice in the sitting (two fixes made by the fresh judge's loop on sc_three_looks_rows), so every check ran again on the final build 39935886ad, deployed mod_hash sha256:c7aeacb86e06a672ad0a2d1252d4c06b720473dec95c54575a402c4e7e4b8f11, game build 1.7.5028 rev893.
Lists: wreckedmachines_solo (22 mods, all five DLC); sc_cannery_tier on wreckedmachines_cannery; sc_study_without_research_reinvented on wreckedmachines_no_research_reinvented. ArchBig is left on wreckedmachines_solo.

## What ran

- **PASS on the final build, 25 of 27 [measured]:** every check but the two journeys, each alone on a fresh debug map (rows.jsonl, newest rows; compact evidence in evidence/).
- **UNMEASURED, 2:** sc_whole_journey and sc_whole_second_order (below).
- **Mod faults found and fixed in the sitting, 2:** the fresh judge of sc_three_looks_rows refused the Kludged autofarmer (it drew the factory mod's whole picture; fixed in 031455f3aa, Patch_AutofarmerLevelPicture, selftest_wm_autofarmer_picture.py red on f165435dff, green on the fix) and the Kludged psychic emanator (it read as the Wrecked one at play zoom; fixed in 327b60a070, a repainted picture kept by an art judge, selftest_wm_levels_at_glance.py red then green). The rows FAIL (MOD), FAIL (MOD), PASS carry mod_fix. Their fresh reads are owed (the steward).
- **Placement fix shown:** sc_switch_machine_off's early FAIL of 2026-11-27 (the placement step not yet built) is answered by mod_fix 96ae55b186: its fuzz selftest over the parent's kernel rc 1, on the fix rc 0 (evidence/mod_fix_96ae55b186/); its fresh read is sound (fix_reviews.jsonl).

## Repairs of checks and scenes

- **sc_three_looks_rows (contract and scene), 39935886ad:** three judges asked for the real alloy forge row, the machines' text and uncut captures. The control is now a row of its own (the plant takes the first spawned Kludged machine), the rows' ground is cleared, the captures are wider, and each capture has a text read. Look c93fc9 then passed: it saw the planted row as not told apart and every real row apart.
- **sc_repair_on_machine (HARNESS), 802f9d7b73:** its facing read took the first thing of a 3x3 rect (a Medicine stack of the quicktest's start). It now reads the Kludged smelter by def. Planted (the wreck staged facing north): FAIL; real: PASS; repaired_check look PASS.
- **sc_marks_agree and sc_old_save:** their repaired_check look passed (c6dbb6937e) once the rows named their plant evidence and one class each (form repairs).
- **The journeys (validation.py, 94d58bc40e onward):** the scenes could not pass as written (no research choice, a reset of the save's research, a blind orders-only control under modcheck, unread clauses of the second order). Repaired: the research chosen and waited, waits that end at readings, ids re-read at the cell after a level change, the mid-repair save on Repair "working", a call recorder for the control, reads of what each machine needs next, the second order's study in the ruin. The start save wm_whole_journey_start is made by make_whole_journey_start (a game-generated ruin map holding both wrecks and a component, reachable; drone traps and wild animals removed; three colonists, benches, stock, the factory research by command).

## The journeys (open)

- Run 6 reached its end by colonists' work: the smelter Refurbished, the cell Kludged and naming the missing component, every "what it needs next" read right; its control refused the harness's food and thirst top-ups, which are now counted by name and held on the row.
- Runs 7 to 12 met the site, not the mod: starvation inside Research Reinvented's RR_Analyse with the top-up off (filed, RIMMANDRAKE_HUNT_RR_ANALYSE_STARVING_BESIDE_FOOD), a slow run, wild animals and colonists going down (wildlife now removed), Hunter drones from ruin traps (now removed). Runs 8 and 9 were stopped by this driver on a misread of waitalive's HUNG (lesson filed).
- Run 12, on the remade save (tile 59745): the smelter stayed Kludged 4 days after its Refurbished order. Not yet read why (the Ancient Component lies about 100 cells from home).
- Owed: the reason for run 12; a full PASS of each journey; for each, a planted run (the repaired check both ways) and a repaired_check look.

## Owed cases

- Blind challenge lane 1 and the road back: as in the first run's record; every check named there now has a PASS on the final build, except whole_journey (both journeys).
- The Conductor classed the two UNRESOLVED rows (sc_repair_cancelled, the early sc_levels_do_their_work) ENVIRONMENT FAULT; their spoiled_by was added from the Conductor's own reasons (form).

## Not done

- **The labelled walk savegame** is not made: this mod has no walk_stage.json and no walk builder yet. Until it exists no row counts at the build match.

## Strange things

strange.jsonl holds 6, none open: FlowWorks load errors (filed), two colonist deaths and natural slate on debug maps (explained), a dehydrated horse (explained), the RR_Analyse starvation (filed), the Hunter drones (explained).

## Exit
```
ingame_rows: {sc_old_save: pass, sc_menu_and_research: pass, sc_no_handouts: pass, sc_ruin_holds_wrecks: pass, sc_rare_wreck_ordinary_map: pass, sc_carry_wreck_home: pass, sc_study_opens_first_project: pass, sc_second_study: pass, sc_repair_on_machine: pass, sc_repair_cancelled: pass, sc_levels_do_their_work: pass, sc_levels_under_settings: pass, sc_forge_plasteel: pass, sc_cell_and_emanator: pass, sc_component_gate: pass, sc_three_looks_rows: pass, sc_marks_agree: pass, sc_switch_machine_off: pass, sc_all_switches_off: pass, sc_whole_journey: unmeasured, sc_whole_second_order: unmeasured, sc_uninstall_during_repair: pass, sc_repair_needs_ground: pass, sc_study_without_research_reinvented: pass, sc_cannery_tier: pass, sc_every_machine_onboarded: pass, sc_caravan_wreck_home: pass}
strange_open: 0
savegame: none
exit_met: false
```
