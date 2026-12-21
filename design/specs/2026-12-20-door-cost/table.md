# What the door checks, how often, and why (2026-12-20)

Line RIMMANDRAKE_CUT_THE_DOOR_CHECK_COST_TIGHT_TESTING_ONLY. The user's order of 2026-12-20, 3:47 PM PST: "That's a big
cost. Reduce that cost right now. This plagued the maturation pipeline. Tight testing only. First find a way to combine
tests until they are as efficient as possible. Then evaluate howbiften each test runs (testing in the door is the most
expensive) and ensure we only check things we absolutely must check for."

## How it was measured

- Source: the door's own timing records, one line per publish (`door_timing.py`), on both machines: SteveDesktop and
  Archmagi `D:\ClaudeWork\logs\rimmandrake\publish_door.jsonl`. They start 2026-12-03, so the red counts below cover
  17 days, not 30. A red is a check that exited non-zero at a door (a form lint's old red that only advises counts too).
- Before, 2026-12-14..20 (both machines, published, ledger-only and check-list edits left out): a publish that
  touches Python, n=1,098, door median 108 s (mean 157), its check phase median 88 s, about 20 checks deferred to the
  tip check per publish by the 120 s budget; a text-only publish, n=1,126, door median 46 s (mean 74).
- The same change sets replayed through the door's row selection, old list (bbf18e3b29) against the new one, summing
  each row's mean door seconds (200 sampled publishes of each kind; an estimate of check-seconds, not wall time; the
  door runs up to 6 at once): Python publish median 175 to 47 s (rows 17 to 9); text publish median 106 to 36 s (rows
  9 to 5).

## What was combined

- One process, one sparse tree, one read of each changed file: the style door (`src/RimMandrake/Utils/style_door.py`)
  now also reads the change with seven whole-tree rules that used to re-read the whole tree in their own processes:
  trap, restore, live settings, retired era, retired word, one path seam, biome twins. Their rows run whole only when
  the rule itself changes, and in the nightly. A reader that cannot look owes its row at that door.
- `inputs_only` rows: the import graph follows every file a check names as text and that file's imports (689 files for
  `steering_numbers.py`), so 13 rows ran at nearly every pipeline landing. A row that reads its files only as text is
  now picked by its own inputs.
- `proof_restore_check.check_py` keeps one file's walks: the whole-tree scan went from 51 s to 28 s with the same 34
  hits (its selftest from 65.7 s to 30.8 s).

## Every whole-tree row

Pipeline tests (`src/RimMandrake/Utils/pipeline_tests.d/`, 595 rows) were not changed: the door already picks each by
the change's import closure and its last green run's reads (`door_reads.py`), and defers the rest to the tip check.
`rule_enforcement.py` is the row below; the fresh read (`fresh_reader.py`) is not a door check (it runs when a line
closes). Every row below also runs once a night (`publish.nightly_door_list` reads the whole list), and the tip check
runs what a door deferred. Places: "door, inputs and import graph" is picked when the change touches its inputs or the
code it imports; "door, its own inputs" is `inputs_only`; "style door on the change" is judged on the change and runs
whole only when its own code changes.

| check | where it runs now | door runs, 2026-12-14..20 / mean s | door reds 2026-12-03..20 | change and reason |
|---|---|---|---|---|
| `selftest_documented_commands.py` | door, inputs and import graph | 44 / 2.9 | 0 of 44 | KEPT: runs only when a file with documented commands changes (44 doors in 7 days). |
| `worldgen_slider_check.py` | door, inputs and import graph | 83 / 3.5 | 0 of 83 | KEPT: guards his standing ruling (no worldgen); runs only on mod C# changes. |
| `selftest_south_draws_front.py` | door, inputs and import graph | 8 / 1.0 | 0 of 8 | KEPT: a fault he reported many times; runs only on its C# (8 doors in 7 days). |
| `selftest_block_delegated_cards.py` | door, inputs and import graph | 280 / 1.5 | 0 of 280 | KEPT: guards the user's attention (cards on delegated classes). |
| `llm_transport_lint.py` | door, inputs and import graph | 83 / 1.5 | 0 of 83 | KEPT: guards his standing ruling (in-game LLM through the CLI); runs only on mod C# changes; 1.5 s. |
| `alarm_route_lint.py` | door, inputs and import graph | 673 / 2.3 | 0 of 673 | KEPT: a misrouted alarm reaches him (or misses him) when the program runs, before any nightly. |
| `offline_sim_lint.py` | door, inputs and import graph | 10 / 0.3 | 0 of 10 | KEPT: 0.3 s; runs only on mod design pages. |
| `check_doc_links.py` | nightly | 341 / 2.5 | 0 of 341 | MOVED to nightly: 0 reds; a dead link reaches no player and no act of the user before the nightly. |
| `selftest_rule_repairs.py` | door, its own inputs | 282 / 3.2 | 0 of 282 | NARROWED: inputs_only on the three lints, time_budget and itself (the import graph picked it at 282 doors). |
| `rule_enforcement.py` | door, inputs and import graph | 57 / 0.3 | 9 of 57 | KEPT: 0.3 s; his ruling of 2026-12-14 (a requirement names its enforcer); 9 reds. |
| `live_wait_lint.py` | door, its own inputs | 261 / 11.1 | 14 of 261 | NARROWED: inputs_only (reads scenes as text; the import graph picked it at every pipeline landing). Kept at the door on scene changes: 14 reds. |
| `selftest_tests_read_no_live_settings.py` | door, its own inputs + style door reads the change | 645 / 17.3 | 99 of 2553 | NARROWED: style door reads changed tests with live_paths; row on the lint, its guard and fixtures (inputs_only). Rescan of 3,088 tests was 25 s. |
| `selftest_proof_restore_check.py` | door, its own inputs + style door reads the change | 482 / 28.1 | 113 of 1979 | NARROWED: style door reads changed src proofs with the same scanner; row on its own files and the proofs its parts 5-6 run (inputs_only). Scanner 51 to 28 s by caching walks (same 34 hits). |
| `selftest_standin_shadowed.py` | door, inputs and import graph | 126 / 3.1 | 0 of 530 | KEPT: a recorded door catch (11-25, refusal_paths.json). |
| `selftest_exec_bits.py` | door, inputs and import graph | 437 / 0.4 | 0 of 2056 | KEPT: 0.4 s; a unit fails 203/EXEC without the bit, on its next start. |
| `selftest_canonical_saves_current.py` | door, inputs and import graph | 8 / 0.3 | 0 of 25 | KEPT: 0.3 s; runs only on its inputs. |
| `selftest_modledger_tree.py` | door, its own inputs | 188 / 9.9 | 148 of 1478 | NARROWED: inputs_only on the ledgers, modledger.py and its imports (model, control_settings, ledger_lint, fulltext). Kept: 148 reds. |
| `selftest_acts_count_prose.py` | door, inputs and import graph | 4 / 15.2 | 0 of 4 | KEPT: guards the user's acts (never weakened). |
| `selftest_game_names_prose.py` | door, inputs and import graph | 207 / 0.3 | 0 of 1109 | KEPT: 0.3 s. |
| `selftest_bench_word_prose.py` | nightly | 1224 / 8.6 | 28 of 5525 | MOVED to nightly: a naming rule (his words 2026-11-03: "Let's not break ourselves for name correctness."), no red since 12-13. |
| `selftest_biome_twins_retired.py` | door, its own inputs + style door reads the change | 664 / 6.3 | 27 of 2911 | NARROWED: style door reads changed src xml/cs/py (keeps its 11-26 catch); a changed BiomeDef owes the row (hash sim); row on its own files (inputs_only). |
| `selftest_retired_era_gone.py` | door, its own inputs + style door reads the change | 940 / 8.1 | 217 of 4027 | NARROWED: style door reads changed paths (path, text, role, thing); row on its own files and the index (inputs_only); allow-row staleness and installed units in the nightly. |
| `selftest_retired_word_gone.py` | door, its own inputs + style door reads the change | 73 / 36.1 | 6 of 1595 | NARROWED: style door reads changed files; row on its own files (inputs_only); ALLOW staleness in the nightly. |
| `selftest_one_path_seam.py` | door, its own inputs + style door reads the change | 704 / 5.8 | 87 of 3074 | NARROWED: style door reads changed .py files; row on the seam, refresh, dump_manifest and the exempt files (inputs_only). |
| `selftest_liveproofs_wrappers_ruling.py` | nightly | 337 / 5.4 | 2 of 1716 | MOVED to nightly: a one-item supersession proof picked at nearly every landing through the import graph. |
| `selftest_rmpaths.py` | door, inputs and import graph | 736 / 2.9 | 0 of 3213 | KEPT: a literal D:\Luke\dev\_<dir> writes into his own tree when the code runs, before any nightly. |
| `selftest_launch_gate.py` | door, inputs and import graph | 341 / 1.1 | 6 of 1724 | KEPT: 1.1 s; 6 reds. |
| `selftest_fauna_normalization.py` | door, inputs and import graph | 296 / 1.2 | 2 of 1560 | KEPT: 1.2 s; 2 reds. |
| `selftest_modlist_order_lint.py` | door, inputs and import graph | 274 / 1.2 | 2 of 1461 | KEPT: 1.2 s; 2 reds. |
| `selftest_fuelsnows_name_cull.py` | door, inputs and import graph | 0 / 0.0 | 0 of 2935 | KEPT as before: the earn-their-place rule already leaves it to the nightly. |
| `selftest_drawn_art_ruled.py` | door, inputs and import graph | 21 / 23.6 | 6 of 141 | KEPT: 6 reds; runs on art and def changes only. |
| `selftest_entrypoint_inventory.py` | door, inputs and import graph | 12 / 17.8 | 0 of 1758 | KEPT as before: never red and not cheap, so the door's earn-their-place rule already leaves it to the nightly. |
| `bare_cuts_lint.py` | door: style door on the change | 0 / 0.0 | 0 of 5 | KEPT as before: the style door judges the change; the whole row runs only when the lint changes. |
| `time_budget_lint.py` | door: style door on the change | 38 / 9.4 | 748 of 1652 | KEPT as before: the style door judges the change. |
| `call_deadline_lint.py` | door: style door on the change | 0 / 0.0 | 0 of 6 | KEPT as before: the style door judges the change. |
| `failure_counter_lint.py` | door: style door on the change | 30 / 8.3 | 92 of 995 | KEPT as before: the style door judges the change. |
| `ledger_lint.py` | nightly | 0 / 0.0 | 0 of 0 | KEPT nightly (as before). |
| `could_not_look_lint.py` | nightly | 0 / 0.0 | 1023 of 1471 | KEPT nightly (as before): it reports and refuses nothing. |
| `selftest_alpha_biomes_census.py` | door, inputs and import graph | 0 / 0.0 | 4 of 1331 | KEPT as before: the earn-their-place rule already leaves it to the nightly. |
| `scene_size_tree_check.py` | door, inputs and import graph | 746 / 2.1 | 4 of 3403 | KEPT: two recorded door catches (11-24, 11-27). |
| `selftest_stage_folders_in_record.py` | door, inputs and import graph | 311 / 0.8 | 0 of 1669 | KEPT: 0.8 s. |
| `selftest_designer_first_version_rules.py` | door, inputs and import graph | 287 / 0.3 | 2 of 1461 | KEPT: 0.3 s; 2 reds. |
| `selftest_static_game_state.py` | door, inputs and import graph | 63 / 0.6 | 8 of 196 | KEPT: two recorded door catches (11-27). |
| `selftest_chain_rows_left_table.py` | door, inputs and import graph | 487 / 0.9 | 0 of 2373 | KEPT: 0.9 s. |
| `selftest_settings_screens.py` | door, inputs and import graph | 99 / 4.3 | 6 of 397 | KEPT: a recorded door catch (11-27). |
| `lint_def_existence.py` | door: style door on the change | 21 / 8.0 | 18 of 1640 | KEPT as before: the style door judges the change. |
| `tests_name_their_part.py` | door, inputs and import graph | 536 / 0.9 | 35 of 2005 | KEPT: 35 reds; 0.9 s. |
| `steering_numbers.py` | nightly | 237 / 5.1 | 0 of 684 | MOVED to nightly: 0 reds in 684 doors; a number in a role page is a form fault the nightly finds within a day. |
| `trap_lint.py` | nightly | 11 / 17.0 | 0 of 11 | MOVED to nightly; the style door reads the change's scripts and their case twins (<1 s). Whole-tree parse was 27 s a Python door. |
| `selftest_trap_lint.py` | door, inputs and import graph | 2 / 20.3 | 0 of 2 | KEPT: runs only when the lint or the hook changes (its inputs). |
| `selftest_block_trap_commands.py` | door, inputs and import graph | 3 / 3.7 | 0 of 3 | KEPT: runs only when the hook or the lint changes. |

## What is untested

- The door seconds after the change are an estimate from replayed selection until real publishes accumulate; the
  after line of the timing records is not read here.
- The nightly's reading of the moved rows was not run here: each moved row keeps its row, and `nightly_door_list`
  reads every row of the list.
- Each style-door reader was proved red on a planted fault and green on its clean twin
  (`src/RimMandrake/Utils/selftest_tests_earn_their_place.py`); an allow-list row that matches nothing, installed
  units, and the biome hash sim are proved only by the whole rows, in the nightly.
