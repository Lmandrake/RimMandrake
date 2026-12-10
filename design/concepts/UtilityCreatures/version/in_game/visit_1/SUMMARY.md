# UtilityCreatures 0.1.0 in-game acceptance, visit 1

Run: RIMMANDRAKE_DRIVE_UTILITYCREATURES_IN_GAME_ACCEPTANCE_VISIT_ONE (detached, seat BENCH, unit rm-detached-bench-rimmandrake-drive-utilitycreatures-in-ga-1796891664), 2026-12-10 00:36-04:20 PST. Game ArchBig, mod list tier `utilitycreatures_list` (13 mods: Harmony, Core and all five expansions, RimBridgeServer, Cherry Picker, SimpleCameraSetting, Character Editor, FlowWorks, Utility Creatures). Final build deployed: 018ba695 (+ a231240e test-only), mod hash sha256:0759e0af..., game 1.7.5028 rev893.

## What ran

1. **Pass on the unfixed build (rows 1-7 then 8-14 of rows.jsonl).** All four scene commands crashed before any bridge call (ImportError of `RimBridgeClient`; 16 of 20 tools called with undeclared parameter names; the log check read keys `drain_log` never returns). The harness was repaired against the live schemas, and the pass rerun: sc_command_yard FAIL (MOD), sc_left_to_nature FAIL (MOD), sc_whole_season FAIL (MOD), T_SPEED_READING FAIL, T_RATE_READING PASS, T_LOG_CLEAN UNMEASURED (SITE), LIVE_SETTINGS_PAGE PASS.
2. **Mod faults found live and fixed in the sitting**, each test first (red on the parent, green on the fix), deployed, then the checks rerun:
   - 40b11bd1: every command gave itself up at vanilla's one-tick `Wait_MaintainPosture` after a finished step (classed OtherJob); the feller felled and replanted chopped stumps (`IsTree` without `!isStump`). Tests: T_ORDER_KERNEL case, T_STUMPS_NOT_TREES (new).
   - 1d4b30c9: a commanded roamer stood at its shut gate (vanilla reads `Pawn.FenceBlocked`); handlers roped it mid-command. Test: T_COMMAND_LEAVES_PEN (new).
   - 0045149d: a rope already under way pulled the animal off a fresh command (`ReleaseFromHandlers`).
   - c830b2e8: the command giver sat below vanilla's random idle nodes (mate, roam) and a long pit was dropped at random; it now sits at Animal_PreMain and yields to hunger, rest and temperature injury. Test: T_COMMAND_THINK_ORDER (new).
   - 18876c47: no home biome for either species: RM_UtilityDigger -> RM_LeaningScrub, RM_UtilityFeller -> RM_FeverWood (delegated call after the filing gate refused the set-down three times; the owner's species sittings may move them). Test: T_SPECIES_DEFS section 5.
   - 1d63bdf7 (the fresh reader's sealed repair of 35d4f9d3): nearest reservable tree, a give-up when every remaining tree is reserved, the mouse-over sign drawn per cell.
   - 018ba695: handlers still roped a commanded digger between two dig steps (`NeedsToBeManagedByRope` is inlined into its callers); `GetPenAnimalShouldBeTakenTo` now answers no pen during a command. Test: T_COMMAND_LEAVES_PEN case; its fresh read (a231240e) strengthened the test only.
3. **Harness and site repairs** (validation.py; the check, never the mod), each found on a live run: a fresh quick-test map per scene (pit depths and signs of earlier runs stayed), redrawn when the site holds a geyser or the map a threat; the home colonists drafted and the site 40 cells off centre (a clear had destroyed the colonists); home area cleared after the scenes' own builds (vanilla auto home put the pens in home, where a pit by nature is never dug); grown trees (a sprout yields no wood); vanilla's HarvestPlant chop order and FlowWorks dig re-orders for the skill-20 colonist controls; a walled yard keeping the loose animals in reach of the staged targets; needs topped up for the colony and the cast (not about needs; the hunger window left alone); measured guards; spoil read over every animal cut (FlowWorks rolls spoil at random); two Cherry Picker/vanilla research load messages recorded as noise after controls; the second-drag job sequence recorded.
4. **Final rows (last 7 of rows.jsonl), all on 018ba695 / hash 0759e0af: 7 of 7 PASS.** Each repaired check was seen FAIL on a planted state and PASS on the build: commands off (yard, season), natures off (nature), a changed default (settings), a warning naming the mod (log), and the true mod plant PF_CALLER_LOAD_FORGETS_COMMAND built and deployed (yard: the load claims FAIL, before 3 cells / after 0).

## The owed cases

- Problem RIMMANDRAKE_FIX_UTILITYCREATURES_REFILL_CHUNK_HALF_LEVEL_FREE: shown in game, sc_left_to_nature: the spoil pit raised a level per gravel (depth 3 -> 0 with gravel 5 -> 2 on one run; refill sign present on every final run).
- two_beasts, inv_two_new_species: one home biome each now (18876c47, sc_command_yard PASS). The look is still a placeholder bear: not read by any check; the fresh judge's look of `walk_beasts` is owed (below).
- clear_trees, inv_cutter_ordered_cut, dig_pit, inv_digger_ordered_pit, inv_exceptional_at_task, given_up, inv_interrupted_dropped, refused_at_drag, inv_refuse_at_click, trained_command, inv_training_directs, inv_drag_command_one_area: sc_command_yard PASS (fell 0.36 and dig 0.14 of the skill-20 colonist's time; wood 184 against 208; hunger give-up 'Gave up digging: hungry'; load keeps the command).
- digger_nature, inv_digger_own_digging, inv_digger_backfills, feller_nature, inv_cutter_own_behaviour, inv_feller_replants, pen_holds, inv_pen_contains_habit: sc_left_to_nature PASS.
- whole_utility: sc_whole_season PASS.
- settings, inv_mod_settings: LIVE_SETTINGS_PAGE PASS.
- The scene Problem (RIMMANDRAKE_SHOW_UTILITYCREATURES_SCENE_REPAIRS_BOTH_WAYS_LIVE): the repaired scenes seen FAIL on PF_CALLER_LOAD_FORGETS_COMMAND (evidence/plant_load_forgets_sc_command_yard.json) and PASS on the build.

## Not done, and why

- **The fresh judge beside the game** (`judge_beside.py look UtilityCreatures live_game --scene walk_nature|walk_beasts`, contracts in version/judge_look_scenes.json) refused to start: `mod_built.py check` reads NOT BUILT because version/build_state.md predates the code change and must be brought up to date by a run that did not write the code (its path to pass). Owed to the steward. The look of `walk_beasts` will meet the placeholder bear art.
- **red_seen for the live deciders**: `maturation.py red-seen` refuses a plant in validation.py and cannot reach the running game with a source plant (it neither builds nor deploys); the planted live readings are on each row (`repair.planted`). The five edited offline deciders are recorded red (version/evidence/red_seen.json).
- fix_reviews.jsonl is the steward's to write.

## Strange things

7 rows in strange.jsonl, each explained (thirst give-up text and thirst not a yield reason: polish; Cherry Picker Deathrest load errors; auto home over player pens; FlowWorks reach residual; a think-node warning on load; wild animals downed far away; the tall grass once eaten). 2 polish lines in polish.md.

## Savegames

Walk save `UtilityCreatures_0.1.0_walk_v2` (7 station signs, N1 AFTER with its START twin, walk_twins ok), on the final build. `UtilityCreatures_0.1.0_walk_v1` (build e9ee93f6) and the early-look keeper `EarlyLook_UtilityCreatures_0.1.0` (build e9ee93f6; grid key early_look_grid_key.md) are kept. The Saves folder was backed up first to D:\ClaudeWork\backups\rimworld_saves_uc_visit1_*. Captures: D:\ClaudeWork\rimmandrake\scratch\uc_v1\ (scenes) and D:\ClaudeWork\rimmandrake\scratch\uc_v1_walk\ (walk stations), each over 1 MB, so not copied here.

## Exit
```
ingame_rows: {sc_command_yard: pass, sc_left_to_nature: pass, sc_whole_season: pass, LIVE_SETTINGS_PAGE: pass, T_SPEED_READING: pass, T_RATE_READING: pass, T_LOG_CLEAN: pass}
strange_open: 0
savegame: C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\UtilityCreatures_0.1.0_walk_v2.rws
exit_met: true
```
