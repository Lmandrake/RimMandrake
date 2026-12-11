# UtilityCreatures 0.1.0 in-game acceptance, visit 2

Run: RIMMANDRAKE_DRIVE_UTILITYCREATURES_IN_GAME_ACCEPTANCE_VISIT_TWO (detached, seat BENCH, unit rm-detached-bench-rimmandrake-drive-utilitycreatures-in-ga-1796960840), 2026-12-10 19:49-21:35 PST. Game ArchSmall (`D:\ClaudeWork\rimmandrake\instances\b\game`, 1.7.5028 rev893). Mod list tier `utilitycreatures_list` (13 mods: Harmony, Core and all five expansions, RimBridgeServer, Cherry Picker, SimpleCameraSetting, Character Editor, FlowWorks, Utility Creatures), swapped in with `modset_builder.py --tier utilitycreatures_list --apply` before a fresh launch. Build deployed: 43ca46b63eb, mod hash sha256:a0ffb695... (`maturation.py game-repair` read the deployed copy equal to the repo; nothing to deploy).

Why a visit 2: the steward (RIMMANDRAKE_ROUTE_UTILITYCREATURES_VISIT_ONE_FAILURES_BACK) found that 25744f9c, 0b5df794 and 43ca46b6 changed the build and the scenes after visit 1's PASS rows, so all 7 checks run again.

## What ran

The pass, one run of each scene command, no change to the mod or the checks:

| check | verdict | reading |
|---|---|---|
| sc_command_yard | UNMEASURED (UNRESOLVED) | 30 of 31 claims PASS; `dig_pit.changed_setting_depth` FAIL: at maxDigDepth 6 the digger gave the command up after one level (depth 1, giveUp OtherJob, needs full) |
| T_SPEED_READING | PASS | fell 1,000 against the colonist's 2,500 ticks (0.40); dig 19,000 against 80,750 (0.24) |
| sc_left_to_nature | PASS | 18 of 18 claims; the refill Problem's fix shown (backfill claims) |
| T_RATE_READING | PASS | digger work share 0.032, feller 0.005, both acted |
| sc_whole_season | PASS | 10 of 10 claims |
| T_LOG_CLEAN | PASS | no new errors in the three scenes and with every setting off |
| LIVE_SETTINGS_PAGE | PASS | shipped defaults, page fields, all-off load clean, defaults restored |

## The sc_command_yard failure: diagnosed in the sitting, cause not found

After the pass, the yard scene was run again from a diagnostic copy that only traces the digger (`evidence/hunt/diag_trace_script.py`; it changes nothing in the mod or the check). Over 10 valid runs on this build, 2 gave the digger's command up with `giveUp OtherJob` ("Gave up digging: interrupted") with its needs topped up: the pass run (changed dig-depth section), and the first traced run (the hunger section read OtherJob in place of Hunger). The other 8 runs PASS every claim. Two more runs were stopped by a hostile arrival and one found no valid map (strange.jsonl); these are not rows.

Theories, one change each:
- The nature urge of 43ca46b6 starts during a command: ruled out by code (`TryEvaluateNature` returns before `StepUrge` while `HasActiveCommand`).
- A path error, after which vanilla starts `Wait`: no path warning for the pass run's digger in Player.log.
- A hungry digger with no food in reach wanders: ruled out live (every plant on the map removed, food 0: the give-up still read Hunger; `evidence/hunt/nofood_experiment.py`).
- 25-tick against 250-tick advances: the 250-tick traced runs 9 and 11 PASS.
- The first runs after a game launch: the first run after a fresh launch (12) PASS.

Untested lead: FlowWorks' `JobGiver_RM_AnimalDrink` sits at Animal_PreMain, priority 100, above the command giver (90). It is unlikely to fire, because the scene tops thirst up every 1,000 ticks.

The interrupting job is not recorded anywhere, so the next step is to catch it. Vanilla's "T: Toggle Job Logging" on the digger works through the bridge (pawnId `Thing_<id>`) and logs each StartJob with its jobGiver. A Kind C hunt is open (Conductor log; note on this item), with item `RIMMANDRAKE_CATCH_UTILITYCREATURES_COMMAND_DROP_BY_JOB_LOG` (needs game-up). The row is UNRESOLVED, so it holds the scene's pass until the item names the job and the next visit runs the scene on the fixed build.

## The owed cases

- Problem RIMMANDRAKE_FIX_UTILITYCREATURES_REFILL_CHUNK_HALF_LEVEL_FREE: sc_left_to_nature PASS on this build (backfill claims).
- two_beasts, inv_two_new_species: sc_command_yard's species claims PASS (one home biome each; trainable after Obedience). The look stays the placeholder bear: walk look `walk_beasts` refused it, and the item is RIMMANDRAKE_SIT_UTILITYCREATURES_SPECIES_LOOK_BEFORE_ART (owner's species sittings).
- clear_trees, inv_cutter_ordered_cut, inv_exceptional_at_task, refused_at_drag, inv_refuse_at_click, trained_command, inv_training_directs, inv_drag_command_one_area, inv_interrupted_dropped, given_up: each claim PASS in the pass run of sc_command_yard. That scene's row is UNRESOLVED, so these bars wait for the hunt.
- dig_pit, inv_digger_ordered_pit: undecided. The changed-setting depth claim failed in the pass run (above).
- digger_nature, inv_digger_own_digging, inv_digger_backfills, feller_nature, inv_cutter_own_behaviour, inv_feller_replants, pen_holds, inv_pen_contains_habit: sc_left_to_nature PASS.
- whole_utility: sc_whole_season PASS.
- settings, inv_mod_settings: LIVE_SETTINGS_PAGE PASS.

## Beyond the checks

The scene captures were looked at: `D:\ClaudeWork\rimmandrake\scratch\uc_v2\yard\`, `...\nature\` and `...\season\`, each over 1 MB, so not copied here. The yard shows the felled stand's wood and stumps, the pits with their spoil and the pen. The nature yard shows the tiled pen unchanged, a "Planted a sapling" sign, and pits outside home. Nothing in them is new except the placeholder bear art, which is already filed. strange.jsonl has 3 rows: the OtherJob give-up (filed) and two harness refusals on fresh quick-test maps (explained).

## Savegame

No new walk save was staged. `UtilityCreatures_0.1.0_walk_v4` (ArchBig Saves, 2026-12-10 15:41 PST) is on this build: 43ca46b6, the 13-mod tier (its modIds read). `walk_twins.py check` reads 7 station signs, 1 aftermath with its START twin. Walk looks on it are sealed in version/judge_looks/verdicts.jsonl (commit 036d308f).

## Exit
```
ingame_rows: {sc_command_yard: unmeasured, sc_left_to_nature: pass, sc_whole_season: pass, LIVE_SETTINGS_PAGE: pass, T_SPEED_READING: pass, T_RATE_READING: pass, T_LOG_CLEAN: pass}
strange_open: 0
savegame: C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\UtilityCreatures_0.1.0_walk_v4.rws
exit_met: false
```
