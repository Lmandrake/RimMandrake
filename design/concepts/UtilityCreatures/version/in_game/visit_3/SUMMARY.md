# UtilityCreatures 0.1.0 in-game acceptance, visit 3

Run: RIMMANDRAKE_DRIVE_UTILITYCREATURES_IN_GAME_VISIT_THREE (detached, seat BENCH), started 2026-12-11 07:23 PST. Game Steve1 (SteveDesktop), tier `utilitycreatures_list`.

## Progress

- 07:30 skeleton written; bridge of Steve1 taken; Steve1 down at start.
- 07:26 tier swapped (13 mods), game-repair deployed UtilityCreatures and FlowWorks to Steve1 (state ok).
- 07:29 the test lane's filler took Steve1 (testq J20261211T152916Z-848300, FlowWorks core_live_rows) and relaunched it on its own 28-mod list: `rimflow bridge take` with RM_GAME_INSTANCE=a on SteveDesktop wrote the ledger only, never Steve1's driver lock (model.ambient_bridge_host read 'a' as Archmagi's bridge). Pipeline defect fixed in this run, test first (commit 57c24fe0d0, lands with the records). A second filler job (LeaningScrub) followed at 07:44; this run takes the lock in the gap after it.
- 08:01 Steve1's lock taken (gen 3454, this run's process) in the gap after the lane's LeaningScrub job; tier re-swapped to 13 mods, game-repair deployed, game relaunched; identity: mod_sha 645343d8b4, mod hash sha256:df38758b..., 1.7.5028 rev893, 13 mods.
- 08:04-08:17 the pass: sc_command_yard 34/34, sc_left_to_nature 18/18, sc_whole_season 10/10, st_settings_page 5/5; 7 of 7 rows PASS.
- 08:18 exploration (evidence/explore.py, explore_run2.json): all-off save/load clean, a digger killed mid-command and a feller hit mid-command clean.
- 08:26 walk save UtilityCreatures_0.1.0_walk_v5 on ArchSmall (walk_twins ok: 7 station signs, 1 aftermath with its START twin); build_state.md brought up to date (bdeda81149) so the fresh judge's look may start; looks walk_nature and walk_beasts running on Archmagi.
- 08:40-09:05 fresh reader on the pipeline fix ac69de8557 (Codex, sealed): repairs 7d89d88358 (walk_save START twin staged on the final paused tick; mutant names validated). Judge looks on walk_v5 recorded (verdicts.jsonl).
- 09:28 walk restaged as UtilityCreatures_0.1.0_walk_v6 on ArchSmall with the repaired script; walk_twins ok; every station captured and read by this run (screenshots/walk_v6/).

## What ran (Steve1, 13-mod tier `utilitycreatures_list`, build mod_sha 645343d8b4, mod hash sha256:df38758b..., 1.7.5028 rev893)

| check | reading | verdict |
|---|---|---|
| sc_command_yard | 34/34 rows, including the visit-2 hunt claims rope_wait_keeps_command, training_pause_keeps_command, stands_beside_its_pit | PASS |
| T_SPEED_READING | commanded work faster than plain: fell 0.31, dig 0.26 of the plain time | PASS |
| sc_left_to_nature | 18/18; the refill Problem shows (depth 3 to 2, gravel 5 to 4) | PASS |
| T_RATE_READING | digger share 0.0375, feller 0.0045 of the time | PASS |
| sc_whole_season | 10/10 | PASS |
| LIVE_SETTINGS_PAGE (st_settings_page) | 5/5 | PASS |
| T_LOG_CLEAN | no new error that names the mod over the season | PASS |

Seven rows, written with `maturation.py visit-row --visit 3`, each with the build_match identity line.

## Beyond the bars (evidence/explore_run2.json, 0 new errors in each)

- E1 all switches off, real save and load: settings persist, the command gizmo hides. The digger's give-up reason reads "interrupted" (polish line).
- E2 a digger killed mid-command: no error, the command dies with it.
- E3 a feller hit 12x8 blunt mid-command: not downed, finished its command and went back to its pen.

## Judge looks (fresh judge beside ArchSmall, `judge_beside.py`, sha bdeda81149, walk_v5)

- walk_nature LOOK-UtilityCreatures-live_game-1-97a406: PASS inv_feller_replants, inv_digger_backfills, pen_holds; COULD NOT LOOK digger_nature, feller_nature (the packet cannot read sign texts; those bars are decided by sc_left_to_nature PASS).
- walk_beasts LOOK-UtilityCreatures-live_game-1-4500e9: REFUSED two_beasts, inv_two_new_species on placeholder bear art. That art waits on the owner's species sitting (RIMMANDRAKE_SIT_UTILITYCREATURES_SPECIES_LOOK_BEFORE_ART), held by the Conductor, so the judge loop stopped there. Neither bar is a row of this visit; the walk decides them.

## Walk save

`D:\ClaudeWork\rimmandrake\instances\b\Saves\UtilityCreatures_0.1.0_walk_v6.rws` (ArchSmall, Archmagi), staged 09:28 PST: stations C1 clear trees, C2 dig a pit, C3 refused at the drag, C4 the button and the Animals tab, N1 left to nature (AFTER with its START twin, staged on the final paused tick), S1 Mod Settings; every label reads "new since your last look". Saves folder backed up first: `/mnt/d/ClaudeWork/backups/rimworld_saves_archsmall_uc_visit3_20261211T082246`. Look cells: `design/concepts/UtilityCreatures/look_cells/UtilityCreatures_0.1.0_walk_v6.json`.

## Strange things

Six, all explained (strange.jsonl): the lane filler taking Steve1 (pipeline fix ac69de8557), the "interrupted" text after switch-off (polish), the walk_nature COULD NOT LOOK (instrument), the v5 START twin (script fix, v6), the ~/rm disk full from another run, a sleeping wild animal's zZ in a capture.

## Exit

```
ingame_rows: {sc_command_yard: pass, sc_left_to_nature: pass, sc_whole_season: pass, LIVE_SETTINGS_PAGE: pass, T_SPEED_READING: pass, T_RATE_READING: pass, T_LOG_CLEAN: pass}
strange_open: 0
savegame: D:\ClaudeWork\rimmandrake\instances\b\Saves\UtilityCreatures_0.1.0_walk_v6.rws
exit_met: true
```
