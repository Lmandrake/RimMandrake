# WB-pipeline-read-utils-20261128-214156 (state: all five members done)

Five fresh-reader tickets, 10 files, read once at present bytes by four bounded Opus readers (read-only, findings with
repros); this run verified each claim, fixed test first, and recorded. One context, no restart.

| ticket | outcome | sha |
|---|---|---|
| RIMMANDRAKE_READ_FIX_EE609C2562_WITH_FRESH_EYES | selftest_static_game_state.py read-clean (stale comment, polish b81a94c354) | 85357e87e7 |
| RIMMANDRAKE_READ_FIX_D5E4C54559_WITH_FRESH_EYES | walk_stage.py FLAGGED: re-save of <save>_SMALL named <save>_SMALL_SMALL, fixed 2e6a327892; verdict-row test gap closed; polish 9f601730da. small_list.py, modset_builder.py read-clean | 5064cd3187 |
| RIMMANDRAKE_READ_FIX_86AF211F72_WITH_FRESH_EYES | maturation_nonmod.py FLAGGED: hand launch hid a mod_work home, fixed 6242c23e33; polish b99696de52. Trend page line fixed 02cba7768c; maturation_trend.py read-clean (polish 116c2465a3) | 6d37db14da |
| RIMMANDRAKE_READ_FIX_A7A61339A7_WITH_FRESH_EYES | cards.py FLAGGED: load_spec left list/dict paths cwd-relative, fixed e922d11fd4; polish b887e60d72. facing_set_sheet.py, runner.py read-clean | 6d37db14da |
| RIMMANDRAKE_READ_FIX_6AE28D85BC_WITH_FRESH_EYES | facing_scale_lint.py read-clean (polish 75c5dded0d) | 6d37db14da |

Disproved claim: small_list "folded FindMod name passes" — deploy (deploy_custom_mods.py stage_rewritten) renames a
folded FindMod name to Baroque Biomes' name in every mod, so held-by-Baroque-Biomes is right.
Filed: RIMMANDRAKE_READ_TANK_PORT_HOSE_VERDICT_FOR_STAGE6_BLOCK (pre-existing red selftest_stage6_checks, FlowWorks).
UNRUN here: selftest_facing_set_sheet, selftest_art_eval past their start (Archmagi-only data).
