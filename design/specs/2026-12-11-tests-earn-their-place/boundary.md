# Tests earn their place: style faults stop at the door, a landing runs the tests that earn their place

Item `RIMMANDRAKE_DOOR_AND_TEST_SELECTION_STYLE_FAULTS_STOP_AT_THE` (a direct line, the Conductor as Troubleshooter,
2026-12-11). The user's words of 2026-12-11: "We must fix this system and make it work first so that it's worth running
more"; "Can we reduce the self testing further by removing any tests that haven't earned their keep?"; "That could be
catastrophic if a lint checker voids a whole run after passing just because of a style violation"; "Why do mod checks
read pipeline code at all?". The measured record of the week: `replay.md` beside this page.

Code: `src/RimMandrake/Utils/style_door.py` (the style door), `src/RimMandrake/rimflow/bare_cuts_lint.py`, the landing
rule of `src/RimMandrake/Utils/test_budget.py` (`landing_selection`, `earns_a_place`, `Record.reds`, the day's list) and
its calls in `tip_check._pass`, `publish._budgeted_checks`, `publish.landing_left_alarms` and `run_selftests.nightly_plan`, the `nightly_only` rows (`publish.tree_selection`,
`tip_check._pass`, the could-not-look row of `publish_tree_checks.json`), part 4's stamp and move rules of
`src/RimMandrake/rimflow/judge_certificate.py` (`unstated_helper`, `reads_decide`, `test_moves`, `moved_only`) with its list
`src/RimMandrake/rimflow/test_moves.json`, the style parts of `src/RimMandrake/Utils/publish.py`
(`style_tree`, `style_gate`, `style_judged_out`, `_STYLE`, and their calls in `door_checks`, `_tree_selected`,
`selected_pipeline`, `lane_deadline`, `_budgeted_checks`), and `src/RimMandrake/Utils/selftest_tests_earn_their_place.py` (the executable promise checks, including actual alarm selection rather than source spelling).
Tests: `src/RimMandrake/Utils/selftest_tests_earn_their_place.py`.

## What it accepts

- **The style door** accepts a candidate commit and the paths its change edits (the door's `changed`, less the ledger
  and state records under `infrastructure/state/`). It runs when one of those paths ends in a code or page suffix
  (`publish.STYLE_SUFFIXES`).

## How the week's breaks passed the door (part 1's evidence)

Read 2026-12-11 from the tip check's record (`~/rm/tip-check/record.jsonl`, Archmagi, 1,260 rows) and the door's timing
records of Archmagi and SteveDesktop (`publish_door.jsonl`, 9,380 lines). A break is a lint's step from green to red on
the tip check; its culprit is the first red commit of the range, found by bisecting the lint on each commit of the range
in a sparse shared clone. 54 breaks of six lints (could-not-look 10, bare cuts 13, time budget 16, call deadline 4,
failure counter 4, boundary check 7); every culprit was found.

| how the culprit landed | breaks |
|---|---|
| the door DEFERRED the lint (the budget fit; `door_first` orders a check first and still lets the fit defer it) | 38 |
| the door ran the lint red and the publish landed (2026-12-04 to 12-06, before `form_only` refused a new form red) | 9 |
| the door cut the lint at its deadline (UNMEASURED, not refused) | 1 |
| no door record names the culprit's sha (a landing by a way that writes no door record) | 6 |

The style door, run on each culprit's own changed files at that commit, reads 38 of the 44 culprits of its five lints
red; the other 6 (time budget) edit the pipeline file list, so the style door owes them the lint's whole-tree row, which
the door then runs with no deadline. The could-not-look lint's 10 are part 3's. It reads green on the 40 commits of the
last 60 on main that edit code (2026-12-11). Its slowest run, every one of the 4,355 files in its scope changed at once,
took 40 s; a usual change takes about 1 s, and its sparse checkout about 2 s.

## Promises

- **style-lints-first-at-the-door.** `door_checks` runs `style_gate` on the change's paths (the ledger left out) before
  its selection, any slot or tree wait, the budget and every other check. A fault refuses the publish there, and no
  other check runs.
- **style-lints-judge-the-change's-own-files.** The style door reads, for each of its seven lints (bare cuts, time
  budget, call deadline, failure counter, def dump, trap, boundary check), only the changed files in the lint's scope, with
  the lint's own rules and list as the candidate holds them. The def dump lint (`lint_def_existence.py`, scope: the `.py`
  files under `src` and `skills`) is a census of every file, so its whole-tree row was one more check for the door's
  budget to defer: the door of 86338f6e63 deferred it with 57 others, and the change's own file went red on main
  (`t_a_census_lint_judges_the_changed_files`). The trap lint (`trap_lint.py`) parsed every tracked script, 27 s at each
  Python-touching door (796b998b42); the door reads the changed scripts and the case twins they take part in, and its
  whole-tree row runs in the nightly (`t_the_trap_lint_judges_the_changed_files`). Two whole-tree audits are read the
  same way, with no row judged out: `proof_restore_check.py` on the changed `src` proofs (and their baseline entries)
  and `live_paths` of `selftest_tests_read_no_live_settings.py` on the changed tests; their rows are selected only by
  their own files and run whole in the nightly (`t_whole_tree_audits_judge_the_changed_files`); so are three name rules
  (`selftest_retired_era_gone.py`, `selftest_retired_word_gone.py`, `selftest_one_path_seam.py`), whose allow-list
  staleness and installed units are read whole in the nightly (`t_name_rules_judge_the_changed_files`); and the biome
  twins name scan, where a changed BiomeDef owes the whole row (`t_biome_twins_read_on_the_change`); and the launch
  scan for `--effort` and a `job_title` title, where a change to a module the launches call into owes the whole row
  (`t_launches_read_on_the_change`); and the source escapes compile (`selftest_source_escapes.py`, every tracked `.py`
  with SyntaxWarning as an error: 5.3 s at 661 doors 2026-12-14..20, never red), which compiles the changed `.py` files
  after its probe (`t_source_escapes_read_on_the_change`); and the two censuses of start calls (`control.sites_in` and
  `work_starters.census`: a new `systemd-run` call on neither list), whose selftests the door's budget deferred, so that
  each new start call went red on main (`t_unit_starts_read_on_the_change`). A change reader
  that cannot look leaves the row it stands in for owed at that door, so the change is read whole instead of by nothing
  (`t_a_change_reader_that_cannot_look_owes_its_row`). Such a row, and a row that reads its named files only as text,
  is marked `inputs_only`: its inputs and its own file select it, never the import graph, which follows each file a
  check names and that file's imports (689 files for steering_numbers) and so picked it at nearly every landing
  (`t_an_inputs_only_row_is_not_picked_by_the_import_graph`). Each fault is one line `REPAIR: <lint>: <file>:<line>: <what>. Fix:
  <fix>`. A fault in a file that the change does not edit is not this change's and is not read. A page is read when the
  change edits it, or edits the tests file that the page's row names.
- **style-lints-are-never-deferred.** The style door runs with no deadline (only `progress_guard`'s silence guard). A
  change that edits a lint's own code or its list (`style_door.LINTS[].own`) cannot be judged file by file: the door
  then runs that lint's whole-tree row as an edited check (never deferred, red on main or not), and waits for its tree
  with no deadline.
- **a-style-red-touches-no-mod-stage.** A style red is a refusal of this publish alone, as a fault of form
  (`Refuse(form_only=True)`): the commit stays on HEAD with its REPAIR lines. The style door and the gate read and write
  no mod's stage, card, test table row, and no ledger event.
- **the-door-does-not-run-a-lint-row-twice.** A whole-tree lint row that the style door read green on the change leaves
  that door's selection (`style_judged_out`); the tip check and the nightly keep every row. A change that edits the
  row's own file keeps the row.

- **the-could-not-look-lint-reports-and-does-not-block.** Part 3. The row of `could_not_look_lint.py` in
  `publish_tree_checks.json` is `nightly_only` (the reason in the row) with `--report`. `publish.tree_selection`, the one
  selection of whole-tree rows of the door and the tip check, never takes a `nightly_only` row, whatever the change;
  the tip check's run of an alarmed check skips it too; the nightly's list (`nightly_door_list`) keeps it. The lint with
  `--report` writes its new places to `<RM root>/could-not-look/new_places.json` and exits 0. The allowlist stays as its
  record. Its danger and the evidence for the change: `design/specs/2026-11-19-probe-result/boundary.md`,
  lint-reports-new-places-in-the-nightly.
- **one-fault-one-red.** Part 2. A style fault in the tree is a red of its lint's whole-tree row alone (and, at a
  landing, of the style door on the change's own files). Each lint's selftest reads fixtures and planted faults, never
  the live tree, and stays green with the fault in the tree: `rimflow/selftest_no_bare_cuts.py` (the lint moved to
  `rimflow/bare_cuts_lint.py`, its own row), `selftest_time_budget_lint.py` (its tree row removed),
  `selftest_call_deadline_lint.py` (the tree row is now `call_deadline_lint.py`, whose main also refuses allowlist slack
  and a missing burn-down date), `selftest_failure_counter_lint.py` and `selftest_boundary_check.py`. A whole-tree lint
  that sees no file reads UNMEASURED or COULD NOT LOOK, never green. The danger: before part 2 each of these five faults
  was read by two rows (the lint and its selftest: for example `time_budget_lint.py` and `selftest_time_budget_lint.py`,
  both rows of `publish_tree_checks.json`), so one fault made two reds, two alarms and two fix tickets, and a selftest
  that is red for the tree cannot say whether its lint still works.

### Part 5: EVER RED OR CHEAP at the tip check and the door

The rule (`test_budget.landing_selection`, `test_budget.earns_a_place`, `CHEAP_S` = 5 s): of today's selection (the
read rule stays on top: the rule only filters it), a test runs at a landing when it has a recorded red, or its median is
5 s or less (or it has no record), or the change edits the test file or its own row in `pipeline_tests.d/tests`, or its
row carries `door_first`, or (at the door alone) it is near the change (`test_budget.near_the_change`, the test-time-budgets
page's door_runs_the_checks_near_the_change_first). Every other test runs in the nightly. The rule follows the one setting
(`test_budget.py off` gives back today's selection at both places).

The replay of the week (`replay.py` beside this page, `replay.md`: 706 landings of the tip check's record, 2026-12-04
15:43 UTC to 2026-12-11 14:00 UTC, 83 real reds):

| rule | selected at a pipeline landing (median / 90th / worst) | check-hours | saved | real reds run at their landing | left to the nightly |
|---|---|---|---|---|---|
| NOW | 272 / 414 / 472 | 278.3 | 0% | 83 of 83 | 0 |
| EVER RED OR CHEAP | 215 / 348 / 407 | 171.7 | 38% | 74 of 83 | 9 |

The 9 reds the rule leaves to the nightly (each the first red that test ever had, so no history rule could keep it):
`Utils/selftest_publish_small_lane.py` (2026-12-04, bf05cc8fbc), `rimflow/selftest_lane_sweep.py` (2026-12-05,
75d61407c9), `rimflow/selftest_mod_owner_hold.py` (2026-12-06, 44361652dc), `rimflow/selftest_router_sim.py`
(2026-12-07, ecd6466c62), `rimflow/selftest_detached_end_record.py` and `rimflow/selftest_filing_gate.py` (2026-12-08,
bc10608f25), `rimflow/selftest_report_cards.py` (2026-12-10, 41ef11743f), `Utils/selftest_steve_visit_feed.py`
(2026-12-10, b848ae23c8), `rimflow/selftest_build_match.py` (2026-12-10, 476deec5ff). Each such red now reaches its
fix the next night, through the same alarm as a tip check red, instead of at its landing; after that red the test has a
record and runs at every landing that selects it.

- **record-holds-every-red.** `test_budget.Record.reds` holds every check with a recorded red: a tip check run whose
  `rc` is red (or a `new_reds` entry), a red check of a REFUSED publish in the door's record, a nightly FAIL. A red in a
  publish that landed, and a green run, are not reds.
- **a-landing-runs-the-tests-that-earn-their-place.** `landing_selection(rows, rec, changed, keep)` keeps, in today's
  order, a test that `keep` names or that `earns_a_place` (edited, door_first, near the change, red before, cheap, no record), and leaves
  the rest; with the changed paths unknown it keeps every test. It never adds a test.
- **the-tip-check-leaves-the-rest-to-the-nightly.** `tip_check._pass` applies the rule after today's selection and the
  alarmed and ejected checks, before the carry of green checks. It keeps, whatever the rule says, an alarmed or ejected
  check, a held red, a deadline-cut check and a fix read first. It records `read_rule_selected` (today's count) and
  `to_nightly`; `selected` is the count after the rule; the journal line ends `read rule N, M to the nightly`. The
  left tests hold no pointer and go to `<RM root>/test-budgets/landing_left.json` with the day's range (the first base
  and the newest tip of each). With the one setting off it runs today's selection.
- **the-door-runs-the-same-rule.** Under the budget, `publish._budgeted_checks` applies the rule to the door's
  selection before the red-on-main skip and the fit, prints the tests it leaves and notes them `to_nightly` in the
  door's timing record (they are not `deferred`: the tip check reads the same range with the same rule). A lint row owed
  a whole-tree reading (part 1) is kept.
- **the-nightly-runs-what-the-landings-left-first.** The nightly's plan (`run_selftests.nightly_plan` ->
  `test_budget.nightly_plan(first=...)`) places the day's left tests before the record order, inside its hour. Every
  check the nightly ran leaves the day's list (`settle_landing_left`).
- **a-nightly-red-files-the-tip-check-alarm.** A nightly red of a test the day's list held files the tip check's alarm
  (`tip_check.alarm`: the incident and the check's one fix ticket) through `publish.landing_left_alarms`, naming the
  day's range and offering the revert of the range's commits that touch the check, beside the nightly's own alarm. The
  runner hands the list up to `nightly_scope` (test processes write nothing live).

### Part 4: a repair of form stales no mod check, and a shared helper is no input of a mod check

The user's question of 2026-12-11: "Why do mod checks read pipeline code at all?" Before part 4, 33 of the mod checks'
own scripts lay in `src/RimMandrake/Utils` beside the pipeline's helpers. WreckedMachines' rows named 20 harness and
build helpers in their reads (`winbuild.py`, `rmpaths.py`, `close_evidence.py`, `game_paths.py`, `modset_builder.py`,
`modcheck/*`), so a repair of form to any of them staled passed checks that it decides nothing in.

What part 4 did:
- The moves. 33 scripts moved by `git mv` into their mods' folders: ExplosiveKnockback 3, FlowWorks 4,
  GimmeSomeSlack 3, Graffiti 9, LeaningScrub 2, Pyrelands 8 and WreckedMachines 4. The list is
  `src/RimMandrake/rimflow/test_moves.json`. Each moved script gets one import line (the `shim`) that puts `Utils`
  back on its path, and its own path text is updated. The test tables' `file`, `reads`, `command` and `observes`
  fields, and every caller, follow the move (`modpack_lint_harness.run`, which finds a mod's own lint in the mod's
  folder; the `mutate_*_fuzz.py` wrappers; FlowWorks' and GimmeSomeSlack's `validation.py`; the selftests that import
  the runners). The stamps (`runs_today`) and the records (`in_game/unrun.jsonl`, `preflight.json`, the blind cycles)
  keep the path they ran on.
- DirectSun's tests stay in Utils. Its 5 test scripts stay there because DirectSun has no mod folder: its code
  spans several mods. They are test scripts (`selftest_*`), so the stamp keeps them as inputs.
- The helper reads. The WreckedMachines rows no longer read the 20 helpers. Four rows that read only their own
  file would have widened to the whole mod folder after the move, because only test files were left in their reads.
  Each now declares what it builds or reads: FlowWorks `T_POND_FILM_OFFLINE`, `T_SHEET_KERNEL_OFFLINE` and
  `T_TRENCH_COVER_CSHARP_OFFLINE`, and LeaningScrub `T_FUZZ`.
- Helpers that decide a result keep their read, with the reason in `reads_decide`. ExplosiveKnockback `T_LINT`
  keeps `lint_mod_defs.py` (its rules) and `lint_scarlands_defs.py` (the readers the rules use). Pyrelands
  `T_VENOM_STAGING` keeps `northstar_driver/tool_schemas.json`: the check FAILs on an undeclared tool or parameter.

The two in-game checks that named a pipeline file:
- ExplosiveKnockback `sc_save_in_air` keeps `Utils/validation_core.py`. `saveload_triplet` makes the save and the
  two loads and gives the IDENTICAL or SAVE_DROPS_STATE verdict that the check reports, so the helper decides the
  result. Its reads are unchanged, so its build is unchanged; the row now states the reason in `reads_decide`.
- WreckedMachines `sc_old_save` drops `Utils/modset_builder.py`. The builder only names the old-save maker's mod
  list. `make_old_save` itself refuses when the mod is loaded, and `scene_old_save` checks after the load that the mod
  is loaded, so the check's own steps verify the list and the builder decides nothing. The row is UNRUN, so no passed
  check moved.

Evidence: every passed check that was fresh before this part is fresh after it, but one (the exception below, whose
cause lies outside the part). Measured on a full clone (with media) of
`f8a882e465` (origin/main) plus this change. Every row's build was compared with its stamp, and every deciding test's red proof with
`judge_certificate`:

| mod | passed | fresh before | fresh after | red proofs + grandfathers before | after |
|---|---|---|---|---|---|
| DirectSun | 12 | 12 | 12 | 12 | 12 |
| ExplosiveKnockback | 38 | 38 | 38 | 23 | 23 |
| FlowWorks | 145 | 145 | 145 | 107 | 107 |
| GimmeSomeSlack | 71 | 11 | 11 | 20 | 20 |
| Graffiti | 19 | 18 | 17 | 4 | 4 |
| Ignition | 23 | 20 | 20 | 11 | 11 |
| LeaningScrub | 10 | 0 | 0 | 0 | 0 |
| Pyrelands | 37 | 11 | 11 | 19 | 19 |
| UtilityCreatures | 12 | 12 | 12 | 11 | 11 |
| WreckedMachines | 17 | 17 | 17 | 8 | 8 |

- The reruns. The rows the move staled were rerun with `judge_certificate.run_offline`, which writes its own
  honest stamps: 185 distinct rows over four passes, all green in the end but the one exception below. A rerun found 2 faults that the text
  rewrite had missed (the planted-lint harness and `selftest_salvage_rule.py` still named the Utils path). Both were
  fixed before the final pass.
- The red proofs. The move changed the command or the bytes of 75 red proofs and grandfathers. 72 carry by the
  move rule below. 3 proofs did not carry, because their files' import fixes are more than path text: FlowWorks
  `PY_FLOWWORKS_KERNEL_ORACLE` and `PY_SWIM_SHORE_REACH`, and WreckedMachines `T_SALVAGE_RULE`. All 3 were proven
  again by replaying their stored planted faults (`maturation.py red-seen <Mod> <test> --replay`).
- The one exception. Graffiti `T_RAID_TAG_BUILT_WALL_ONLY` keeps its last stamp, which now reads stale. Its run
  reads the game's def dump, and SteveDesktop has none, so it exits UNMEASURED there. Its next run on a machine with a
  def dump restamps it.

- **a-shared-helper-is-no-input-of-a-mod-check.** `judge_certificate.test_paths`, which gives the content a mod
  check's stamp covers, leaves out every read under `src/RimMandrake/Utils/` or `src/RimMandrake/rimflow/` that is not
  one of these:
  - the row's own file;
  - a test script (`selftest_*` or `test_*`);
  - a read named in the row's `reads_decide`, together with the result it decides (an empty reason states nothing).

  A change to an unstated helper leaves the check's build unchanged; a change to a stated helper stales the check.
- **a-move-alone-keeps-a-red-proof.** `judge_certificate.moved_only(root, old_blob, path)` is True when the file at
  `path` equals the proven git blob after two steps: the moved paths of `rimflow/test_moves.json` are written back to
  their old places, and the one `shim` line is dropped. When it is True, a red proof recorded on the old path and
  command still stands for the moved test (`_red_proof_matches`), and so does a grandfather (`certify`). An edit
  beyond the move, or a command that differs by more than the move, owes the proof again. With no move recorded,
  nothing carries.

## Not yet promised

- None. A test moved later carries its proof only when its move is added to `rimflow/test_moves.json`.

## Limits

- None new. `CHEAP_S` (5 s) is a selection line, not a limit: it ends no work (a test it leaves runs in the nightly). The style door's run is bounded by `progress_guard.SILENCE_S` (a run that prints nothing ends), not by a
  wall cap: a wall cap could end a slow but working run and let the change land unread.
