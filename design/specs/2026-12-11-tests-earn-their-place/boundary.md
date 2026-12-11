# Tests earn their place: style faults stop at the door, a landing runs the tests that earn their place

Item `RIMMANDRAKE_DOOR_AND_TEST_SELECTION_STYLE_FAULTS_STOP_AT_THE` (a direct line, the Conductor as Troubleshooter,
2026-12-11). The user's words of 2026-12-11: "We must fix this system and make it work first so that it's worth running
more"; "Can we reduce the self testing further by removing any tests that haven't earned their keep?"; "That could be
catastrophic if a lint checker voids a whole run after passing just because of a style violation"; "Why do mod checks
read pipeline code at all?". The measured record of the week: `replay.md` beside this page.

Code: `src/RimMandrake/Utils/style_door.py` (the style door), `src/RimMandrake/rimflow/bare_cuts_lint.py`, the landing
rule of `src/RimMandrake/Utils/test_budget.py` (`landing_selection`, `earns_a_place`, `Record.reds`, the day's list) and
its calls in `tip_check._pass`, `publish._budgeted_checks`, `publish.landing_left_alarms` and `run_selftests.nightly_plan`, the `nightly_only` rows (`publish.tree_selection`,
`tip_check._pass`, the could-not-look row of `publish_tree_checks.json`), the style parts of `src/RimMandrake/Utils/publish.py`
(`style_tree`, `style_gate`, `style_judged_out`, `_STYLE`, and their calls in `door_checks`, `_tree_selected`,
`selected_pipeline`, `lane_deadline`, `_budgeted_checks`).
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
- **style-lints-judge-the-change's-own-files.** The style door reads, for each of its five lints (bare cuts, time
  budget, call deadline, failure counter, boundary check), only the changed files in the lint's scope, with the lint's
  own rules and list as the candidate holds them. Each fault is one line `REPAIR: <lint>: <file>:<line>: <what>. Fix:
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
row carries `door_first`. Every other test runs in the nightly. The rule follows the one setting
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
  order, a test that `keep` names or that `earns_a_place` (edited, door_first, red before, cheap, no record), and leaves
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

## Not yet promised

- Part 4 (a repair of form stales no mod check) adds its promises here when it lands.

## Limits

- None new. `CHEAP_S` (5 s) is a selection line, not a limit: it ends no work (a test it leaves runs in the nightly). The style door's run is bounded by `progress_guard.SILENCE_S` (a run that prints nothing ends), not by a
  wall cap: a wall cap could end a slow but working run and let the change land unread.
