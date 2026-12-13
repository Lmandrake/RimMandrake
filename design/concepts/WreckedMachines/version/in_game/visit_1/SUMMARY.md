# WreckedMachines 0.1.0: in-game visit 1 (run two, and its continuation)

Driver: the detached runs of RIMMANDRAKE_DRIVE_WRECKEDMACHINES_IN_GAME_VISIT_ONE_RUN_TWO, seat BENCH, game ArchBig. The first run (2026-12-12 23:45 to 2026-12-13 02:05 PST) ran every check once on build a2f0a53bf9; its record is in git (7a6f6a00ff). The continuations (02:11 to about 11:20 PST) are summarised here.
Build: the mod changed twice in the sitting (two fixes made by the fresh judge's loop on sc_three_looks_rows), so every check ran again on the final build 39935886ad, deployed mod_hash sha256:c7aeacb86e06a672ad0a2d1252d4c06b720473dec95c54575a402c4e7e4b8f11, game build 1.7.5028 rev893.
Lists: wreckedmachines_solo (22 mods, all five DLC); sc_cannery_tier on wreckedmachines_cannery; sc_study_without_research_reinvented on wreckedmachines_no_research_reinvented. ArchBig is left on wreckedmachines_solo.

## What ran

- **PASS on the final build, 27 of 27 [measured]:** every check but the two journeys alone on a fresh debug map; the two journeys on the start save wm_whole_journey_start (rows.jsonl, newest rows; compact evidence in evidence/).
- **Mod faults found and fixed in the sitting, 2:** the fresh judge of sc_three_looks_rows refused the Kludged autofarmer (it drew the factory mod's whole picture; fixed in 031455f3aa, Patch_AutofarmerLevelPicture, selftest_wm_autofarmer_picture.py red on f165435dff, green on the fix) and the Kludged psychic emanator (it read as the Wrecked one at play zoom; fixed in 327b60a070, a repainted picture kept by an art judge, selftest_wm_levels_at_glance.py red then green). The rows FAIL (MOD), FAIL (MOD), PASS carry mod_fix. Their fresh reads are owed (the steward).
- **Placement fix shown:** sc_switch_machine_off's early FAIL of 2026-11-27 (the placement step not yet built) is answered by mod_fix 96ae55b186: its fuzz selftest over the parent's kernel rc 1, on the fix rc 0 (evidence/mod_fix_96ae55b186/); its fresh read is sound (fix_reviews.jsonl).

## Repairs of checks and scenes

- **sc_three_looks_rows (contract and scene), 39935886ad:** three judges asked for the real alloy forge row, the machines' text and uncut captures. The control is now a row of its own (the plant takes the first spawned Kludged machine), the rows' ground is cleared, the captures are wider, and each capture has a text read. Look c93fc9 then passed: it saw the planted row as not told apart and every real row apart.
- **sc_repair_on_machine (HARNESS), 802f9d7b73:** its facing read took the first thing of a 3x3 rect (a Medicine stack of the quicktest's start). It now reads the Kludged smelter by def. Planted (the wreck staged facing north): FAIL; real: PASS; repaired_check look PASS.
- **sc_marks_agree and sc_old_save:** their repaired_check look passed (c6dbb6937e) once the rows named their plant evidence and one class each (form repairs).
- **The journeys (validation.py, 94d58bc40e onward):** the scenes could not pass as written (no research choice, a reset of the save's research, a blind orders-only control under modcheck, unread clauses of the second order). Repaired: the research chosen and waited, waits that end at readings, ids re-read at the cell after a level change, the mid-repair save on Repair "working", a call recorder for the control, reads of what each machine needs next, the second order's study in the ruin. The start save wm_whole_journey_start is made by make_whole_journey_start (a game-generated ruin map holding both wrecks and a component, reachable; drone traps and wild animals removed; three colonists, benches, stock, the factory research by command).

## The journeys

- Run 6 reached its end by colonists' work; runs 7 to 11 met the site, not the mod: starvation inside Research Reinvented's RR_Analyse with the top-up off (filed, RIMMANDRAKE_HUNT_RR_ANALYSE_STARVING_BESIDE_FOOD), a slow run, wild animals and colonists going down (wildlife now removed), Hunter drones from ruin traps (now removed). Runs 8 and 9 were stopped by this driver on a misread of waitalive's HUNG (lesson filed).
- **Run 12 (UNRESOLVED, classed SITE):** the smelter stayed Kludged 4 days after its Refurbished order because the map held no industrial component. The start save's 14 components lay on open ground: HP 70 in the start save, 11 at HP 38 in the mid save, none in run 12's Autosave-6; a deteriorating stack is destroyed whole at 0 HP. Steel balanced exactly (400 left) [measured; evidence/journey_run12_stock_reads.json]. **SITE repair 948c6d5c4d:** _stock_on_shelves puts the components on a vanilla small shelf (preventDeteriorationOnTop) at the journeys' start and in the maker.
- **Run 13 (APPARATUS FAULT, HARNESS):** the journey reached its end (smelter Refurbished 27500 ticks after its order; cell Kludged naming the component), and the orders-only control failed on three jawa/clear_ui calls: the captures' own UI clear. **HARNESS repair 9cc300227a:** the control passes it; selftest_wm_journey_control.py (9 planted calls flagged, 14 allowed acts passed) rc 1 on 948c6d5c4d, rc 0 on the fix.
- **sc_whole_journey PASS (run 14), 4 of 4 rows** [measured]. Planted: the Ancient Component forbidden before the last order -> FAIL "the repair order ... is unavailable: Needs an Ancient Component lying unforbidden on the map." A first plant that only skipped the allow read PASS: the ruin's component lies allowed in this save (strange.jsonl, explained).
- **sc_whole_second_order PASS, 3 of 3 rows** [measured]: the cell Refurbished, the smelter Kludged naming the component; the study done in the ruin counted at home and kept its progress over the reload. Planted: the component forbidden at the start -> FAIL for the same reason.
- **repaired_check look PASS** on 9cc300227a for both (LOOK-WreckedMachines-repaired_check-1-432e1f, sealed; two polish lines in version/polish.md).
- **Fresh reads of this run's code:** the read of ba83940a60 passed walk_build.py and sealed a TEST GAP on selftest_wm_journey_control.py; its repair 4494a1cfe9 (the control passes a static_call only for the proof type's read methods) landed, and both journeys' recorded proof calls (Level, Projects, Repair) are on that list, so their PASS stands. That repair was committed by hand and landed unstamped, so the read looped 55 minutes; fixed in ceb04deb1d (fresh_read_beside.UnstampedRepair is not retried; the reader lands only by ./publish -m), whose own fresh read sealed with a test repair (174d6ac9fd).
- Before these runs, ArchBig's ModsConfig.xml was found on modcheck's composed 29-mod list (a run whose MODCHECK_KEEP_MODLIST never reached python.exe: WSLENV's /u flag drops it). The running game had loaded wreckedmachines_solo; ArchBig was stopped, the solo list written, the game started again and game-repair read ok before runs 14 onward.

## Owed cases

- Blind challenge lane 1 and the road back: as in the first run's record; every check named there now has a PASS on the final build, except whole_journey (both journeys).
- The Conductor classed the two UNRESOLVED rows (sc_repair_cancelled, the early sc_levels_do_their_work) ENVIRONMENT FAULT; their spoiled_by was added from the Conductor's own reasons (form).

## The walk savegame

- **WRECKEDMACHINES_0.1.0_WALK_REBUILT_20261213_111405** on ArchBig, list wreckedmachines_solo (22 mods), staged by `walk_stage.py WreckedMachines --game ArchBig --rebuild`: READY, 8 stations labelled and captured, no exception since the load [measured]. The map is built by src/RimMandrake/WreckedMachines/walk_build.py (design/concepts/WreckedMachines/version/walk_stage.json) with the scenes' own staging helpers: four stations of machine rows (each line Wrecked, Kludged, Refurbished, then the original), a repair in the middle (a colonist at work on a wrecked smelter on factory floor), a study under way (one session of three done), the last repair with the Ancient Component beside a Kludged smelter, and a sign for the Mod Settings screen and where wrecks are found. No station shows an aftermath, so no START twin is owed. The Saves folder was backed up first (D:\ClaudeWork\backups\rimworld_saves_archbig_20261213T110125, 563 files, 0 failed).

## Strange things

strange.jsonl holds 8, none open: FlowWorks load errors (filed), two colonist deaths and natural slate on debug maps (explained), a dehydrated horse (explained), the RR_Analyse starvation (filed), the Hunter drones (explained), a bridge-spawned colonist stuck in a vanilla LayDown exception on the walk build (explained), the ruin's Ancient Component lying allowed (explained).

## Exit
```
ingame_rows: {sc_old_save: pass, sc_menu_and_research: pass, sc_no_handouts: pass, sc_ruin_holds_wrecks: pass, sc_rare_wreck_ordinary_map: pass, sc_carry_wreck_home: pass, sc_study_opens_first_project: pass, sc_second_study: pass, sc_repair_on_machine: pass, sc_repair_cancelled: pass, sc_levels_do_their_work: pass, sc_levels_under_settings: pass, sc_forge_plasteel: pass, sc_cell_and_emanator: pass, sc_component_gate: pass, sc_three_looks_rows: pass, sc_marks_agree: pass, sc_switch_machine_off: pass, sc_all_switches_off: pass, sc_whole_journey: pass, sc_whole_second_order: pass, sc_uninstall_during_repair: pass, sc_repair_needs_ground: pass, sc_study_without_research_reinvented: pass, sc_cannery_tier: pass, sc_every_machine_onboarded: pass, sc_caravan_wreck_home: pass}
strange_open: 0
savegame: C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\WRECKEDMACHINES_0.1.0_WALK_REBUILT_20261213_111405.rws
exit_met: true
```
