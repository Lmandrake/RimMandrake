# The Maturation Pipeline's tests are switched off at the door, the tip check and the nightly

His order, 2026-12-20 7:35 PM PST (said `S20261221T033525Z-c923`): "Please disable tests of the maturation pipeline even at night. We are not wanting to maintain that code actively right now."

Danger guarded: a red in Maturation code that nobody maintains (the pipeline is stopped, his order of 2026-12-19) refuses a landing of HanSolo, rimflow or mod work, or files a fix ticket that no worker will take.

Code: `src/RimMandrake/Utils/maturation_tests_off.py`. The switch: `src/RimMandrake/Utils/maturation_tests_off.json` (`"off": true`, the listed `"tests"`). Tests: `src/RimMandrake/Utils/selftest_maturation_tests_off.py`.

## ACCEPTS

- A list of test paths, and one flag. The files and the rows in `pipeline_tests.d` stay; only the selection leaves them out.
- A listed test is one whose subject is Maturation machinery (`maturation*.py`, the designer, coverage judge, walk, report cards, mod ledger, preflight, fast add) and whose other imports are plumbing it only drives. A test that also covers HanSolo, WholeGame, the ledger, the door, accounts, the game locks or the bridge is not listed.

## PROMISES

- **switch_on_leaves_every_row.** with `"off": false`, or no switch file, no row is removed.
- **switch_off_removes_listed_rows_and_keeps_the_rest.** `publish.pipeline_cfg` (the door, the tip check, the nightly door list) returns the rows without the listed tests and holds the removed rows in `switched_off`.
- **door_skips_a_change_to_a_maturation_file_and_prints_the_line.** a change to a Maturation file selects none of the listed tests, and the door prints one line that names the switch file and the count of listed tests that change would have selected.
- **door_leaves_a_live_change_unchanged_and_prints_no_skip_line.** a change that selects none of the listed tests selects what it selected before and prints no skip line.
- **tree_checks_skip_the_listed_and_print_the_line.** the whole-tree checks in the list are skipped the same way.
- **nightly_set_skips_the_listed_and_counts_them.** The nightly's mod test set leaves the listed tests out and reports how many.
- **nightly_door_list_skips_the_listed_pipeline_and_tree_rows.** The nightly's door list leaves out the listed pipeline and whole-tree rows and prints the same skip line with the count.
- **skip_line_names_the_switch_the_count_and_not_a_pass.** the line holds the switch path, the count, the words `NOT passed` and the command that turns the tests back on.
- **unreadable_switch_turns_nothing_off_and_says_so.** a switch file that cannot be read runs every test and says so on stderr (more tests, never fewer).
- **real_switch_lists_only_files_that_exist.** The real list holds only files of the tree.
- **real_switch_keeps_the_live_tests_on.** The real list holds none of the named live tests (game lock, accounts, publish, nightly scope, shared lists, list dispatch, detached helper, control).

## TURN IT BACK ON

`python3 src/RimMandrake/Utils/maturation_tests_off.py on`, then `./publish` the changed JSON.
