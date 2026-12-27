# Publish door selection boundary

Code: `src/RimMandrake/Utils/publish.py`, `src/RimMandrake/Utils/door_timing.py`, `src/RimMandrake/Utils/door_reads_refresh.py`, `src/RimMandrake/Utils/publish_tree_checks.json`,
`src/RimMandrake/Utils/run_selftests.py`, `src/RimMandrake/Utils/door_reads.py` and `src/RimMandrake/Utils/door_reads_hook/sitecustomize.py`.

The door accepts a candidate commit and its changed paths. It compares the checked commit with the origin commit
under it. A comparison with an unreadable base cannot prove a failure
pre-existing. Remote writes can still race the push. Host state and opaque child processes remain outside what
the Python read hook can prove.

Offline simulation is yes. Local Git fixtures reproduce the comparisons, hook events and a blocked wide lane.
Historical changes exercise the same selector as a publish. The historical job logs supply elapsed times. A
selection replay measures which checks run and takes no reading of their wall time.

## Promises

- **tree_checks_follow_their_inputs.** A declared path, check file or imported file selects its check. A check
  without a readable declaration runs. Both names of a rename are inputs.
- **historical_catches_keep_their_check.** Each mod-relevant whole-tree refusal in the refusal census still
  selects the check that caught it.
- **unrelated_existing_red_warns_once.** A comparable failure already on origin gives one warning and does
  not refuse an unrelated edit. A new or unproved failure, or one whose reported cause the change touches,
  still refuses.
- **directory_open_does_not_read_descendants.** Opening a directory does not count as reading its files.
  Directory listings still react to membership changes. A Git command that reads a named subtree keeps that
  dependency. The refresh revisits an older record that cannot tell those reads apart. Legacy door selection
  keeps the check in scope until the refresh updates the record.
- **publish_charges_its_own_delta.** The candidate's paths select the pipeline tests whose recorded reads
  intersect the delta, even when an earlier landing made a record stale. The test's own path, its recorded imports,
  and declared input globs also select it. Blind records still supply the reads they captured. An unseen input
  needs a declaration to select its test at the door. The refresh covers blind and missing records.
- **a_record_only_commit_selects_no_incidental_reader.** A change to a record file (`door_reads.RECORD_GLOBS`: ledger
  shards, the control store's snapshot and acts, code review records, the Gemini worker's claims, conversation records, a mod's
  `version/test_table.json` and its `version/judge_looks/verdicts.jsonl`) selects no pipeline test
  by an observed read, a Git read, or a listing of that path. A record file selects a test only when the row's `inputs`
  names it (`a_check_that_declares_a_record_keeps_it`), and any other path of the same change still selects as before
  (`a_record_beside_code_selects_by_the_code`, `a_change_with_no_record_selects_as_before`,
  `a_record_never_changes_what_a_non_record_selects`, `a_new_record_file_selects_no_lister`). Evidence
  (2026-12-07): the 17 record-only commits `db420133d8..94e761d455` selected 118 checks, 80 of them on the one read of
  `ledger/events/RUNNER.jsonl` by a `rimflow` child that reads the checkout's whole ledger while the check asserts on
  fixtures of its own; the 99 record-reading pipeline tests gave the same verdict on the records of the base and of
  the tip. Danger: a check that truly reads live records and goes red from a record line, without declaring them. The
  record's own lint (`ledger_lint`, a tree check whose inputs name the ledger) and `selftest_liveproofs_wrappers_ruling`
  (inputs name the ledger) still read each line; a new such check declares its record in `inputs`. Mod tables and
  verdicts (2026-12-15, `a_mod_table_or_verdict_line_selects_no_hermetic_test`): 115 table-only publishes since 12-09
  selected 2,149 checks, mostly by the maturation selftests' `git status -- design/concepts` write guard and their
  `git show <pinned sha>` fixtures; every live table and verdicts file changed (cut, torn, deleted, added) in a clone
  changed the verdict of 6 of the 108 tests those publishes selected. The 5 that check live tables on purpose declare
  them in `inputs` (`a_live_table_census_stays_selected_by_its_row`); `selftest_report_cards` reads its WreckedMachines
  verdicts at a pinned sha. Test: `src/RimMandrake/Utils/selftest_door_record_files.py`.
- **a_background_row_leaves_the_door.** A pipeline test row with `background` (its text names the harm that the test
  guards and why a red found at the tip is cheap) is not selected by its recorded reads or its `inputs` globs. An edit
  of the test or of its row selects it, and so does a refresh red on a path that the change touches. The refresh runs
  it at the tip like every other row and raises the door alarm on a red. Item
  `RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED`.
- **a_platform_row_waits_for_the_tip_on_another_machine.** A pipeline test row with `platform` (`linux`: the test
  reads `/proc` or drives systemd) is not run by a publish on a machine of another platform (the Work Desktop is
  `darwin`). The door prints one line that names each such check and leaves it to the tip check and the refresh on
  Archmagi, which run it like every row. Failure that happened: `selftest_detached_reap.py` refused the Work Desktop's
  publish of 3 finished jobs (2026-12-02 two, 2026-12-08 `RIMMANDRAKE_QUIET_CLONE_RETURN_NOTICE_WITH_NOTHING_LEFT`).
- **legacy_pipeline_selection_can_be_restored.** Set `PUBLISH_LEGACY_PIPELINE_SELECTION=1` for the previous
  pipeline selection and refusal policy. With an unknown candidate delta the door runs the pipeline suite.
- **a_fixture_red_stays_off_the_alarm_ledger.** A pre-existing red in a repo that does not hold the door's code
  records no publish incident, whatever root settings the process carries. A clone of this repo still records one.
- **no_pipeline_checks_need_no_wide_slot.** A publish with zero selected pipeline tests takes the independent
  lane, even when wide publishes hold every tree-check slot. A wide publish stays under the shared slot limit.
- **small_publish_passes_held_slots.** A publish that selects fewer than `SMALL_LANE_MAX` pipeline tests takes the
  independent lane, even when wide publishes hold every tree-check slot. Every selected check still runs, each still
  waits for a check slot (`treecheck_slots.check_slot`), and a red still refuses. On a machine that keeps one tree
  (`PUBLISH_TEXT_IN_SLOT`) a publish with any pipeline test still takes the wide slot.
- **independent_trees_never_shared.** Two publishes never run their checks in one independent-lane tree at one time.
  The lane has `text_n()` trees; a publish takes a free one, and waits while every one is held. A tree past
  `text_n()` is removed when no publish holds it.
- **door_keeps_a_timing_record.** Each publish appends one JSON line to the door's timing record: its start, its run,
  its lane, its checked candidate, base and paths when available, its waits for a tree-check slot and for an independent tree, the seconds of each check and its wait for a
  check slot, why each selected pipeline test was selected, and its result. A record that cannot be written prints
  one WARNING line and never stops the publish.
- **refresh_keeps_records_fresh.** The timed refresh (`rm-door-reads-refresh.timer`) runs, on a full checkout of
  origin/main, each pipeline test with a stale, missing or blind record, subject to
  `refresh_skips_blind_tests_on_non_pipeline_changes` for blind records. It keeps a fresh
  record of each green run, so the next wide publish leaves out the tests whose fresh record reads no changed path.
  The refresh takes no tree-check
  slot. Run by hand, it starts a batch of tests only while the machine's load is under its line (`machine_load_per_core` in
  `list_dispatch.json`); over the line, or with the load unreadable, it stops and says why. Its reading is
  `<RM_ROOT>/door-reads-refresh/reading.json`.
- **a_bounded_refresh_runs_past_the_load_line.** Item `RIMMANDRAKE_OPEN_GATE_CAPACITY_AND_TIP_VERIFIER_TONIGHT`. The unit
  runs the refresh in `rm-verifier.slice` (`CPUQuota`, `MemoryMax`) with `RM_REFRESH_BOUNDED=1`: the load line does not
  stop it, and its tests take no check slot of the publishes (`RM_PUBLISH_CHECK_SLOT_HELD`). Evidence: on 2026-12-03 the
  load line ended most runs on both machines while processors stood idle (SteveDesktop: six tests, then load 23.6 on
  18 cores).
- **refresh_finishes_a_pass_on_one_tip.** A pass is one tip's todo run to its end. A run stays on the tip of an unfinished
  pass while that tip is on origin/main, so churn on main cannot keep a pass from finishing. A finished pass moves the
  next run to the newest tip.
- **refresh_yields_to_a_waiting_tip_check.** A tip check that finds the shared `verifier.lock` held waits for it and
  holds `<RM_ROOT>/tip-check/wait.lock` while it waits. Before each batch the refresh looks at that lock; when a tip
  check waits, the refresh gives it `verifier.lock`, takes the lock back when the tip check is done, and goes on with
  its pass in the same run (`give_way`; the reading counts `gave_way` and `gave_way_s`). The tip check waits one batch
  and the refresh's setup, never a pass. (Measured 2026-12-07 04:33 to 06:51 PST: refresh passes held the lock 1258 to
  1607 s each; the tip check was refused 41 times in 3 hours, and the pointer stood. The earlier fix, a turn of 600 s
  and then an exit, landed at 05:33 but never ran: the timers run the pointer's code, and the pointer could not pass it.)
- **refresh_reads_its_oldest_uncovered_landing.** The reading names the last finished pass (`last_pass`) and the age of
  the oldest landing on origin/main that no finished pass covered (`oldest_uncovered_s`, `oldest_uncovered`): 0 when the
  last pass is at the tip; with no finished pass yet, the time since the first run. A run stopped at the load line
  fetches first, so the age reads origin as it is.
- **refresh_red_raises_the_door_alarm.** A test red twice in the refresh (once in its batch, once alone) raises the
  publish incident (`publish:tree_red:<test>`, the alarm of a red whole-tree check on origin), with the test and the
  commit range of origin/main since the last refresh, and keeps no record. A planted red in a repo that holds the door,
  under the machine's `RM_ROOT`, writes the incident through the real route (`tree_red_alarm`, `incident.signal`).
- **refresh_red_is_not_a_failed_unit.** A refresh that found a red and recorded its incident exits 0, so the unit does
  not read as a dead timer (`timers.failed_units`). It exits 1 only for a red whose incident could not be recorded.
  Evidence: on 2026-12-03 each finished pass with one red left the unit failed and rang the timer alarm again.
- **refresh_runs_under_the_door_bypass.** The door's bypass variables (`publish.SKIP_VARS`) skip the door's checks
  only. The refresh drops them before it runs a test, so a test of the door does not read them. Evidence: the pass that
  began on 2026-12-04 at 8:53 AM PST ran under the owner's bypass and raised the publish incident; four of its reds pass
  without the variables.
- **refresh_resumes_each_tip_once.** A completed attempt is checkpointed at its exact origin tip. A later run
  resumes an interrupted tip without repeating the completed attempts. The next tip rechecks outstanding reds.
- **refresh_skips_blind_tests_on_non_pipeline_changes.** When `last_pass` already ran blind tests and `last_pass..sha`
  touches no `pipeline_scope` path (e.g., ledger-only or journal-only commits), the refresh skips re-running permanently
  blind records (`stale`, `none`, and `reds` still run). Any `pipeline_scope` change re-runs blind records as before.
- **refresh_runs_blind_tests_no_oftener_than_its_setting.** With `RM_REFRESH_BLIND_EVERY_S` set, the refresh lets the blind
  tests wait until that many seconds after their last run; the reading says `blind_waits`. A pipeline change that they waited
  out stays owed: the comparison starts at the tip they last ran at (`blind_sha`). Stale, missing and red tests never wait.
  The unit of both machines sets 21600 s: a blind test makes no record that the door can use. The tip check runs the blind
  tests that a landing selects, and the nightly runs them all. Evidence: Archmagi's 68 passes in the 72 h to 2026-12-27
  1:30 PM PST took 111,252 processor-seconds, about 1,150 of each pass for blind tests; Guardian's pass of 2026-12-22 14:24 PST ran 121 tests, 112 of them blind, in 46
  processor-minutes and made 5 records.
- **publish_refuses_a_known_red_on_its_cause.** The door selects a refresh red when the delta touches a path
  named by its failure, even when the hook missed that path. A comparable red refuses when the change touches
  the check or a reported input. An unrelated change can pass, and a green repair can land. An unreadable
  refresh state makes the door ask for a readable record before it can apply this rule.
- **refresh_retries_a_lost_fetch_race.** A refresh whose fetch loses the ref update to another process in the same
  clone fetches again, three tries in all. Three lost tries, or any other fetch fault, read could not look.
- **footer_lands_pipeline_code_once.** The footer of every detached brief tells a run to land its pipeline code once,
  and its notes and text between, which take no tree-check slot.
- **a_form_red_the_commit_caused_is_handed_back.** A form check (`form: true` or `form_diagnostic`) that a commit makes
  newly red, or adds a new finding to, is handed back to its maker at `./publish` (refused with the fault, its repair
  and `"a fault of form"`, keeping the commit on HEAD; a `MECHANICAL` check still tries automatic repair first and hands
  back only when the repair cannot clear a new red). A form red already red the same way on origin/main before the commit
  lands with its `FORM:` line as today. Item `RIMMANDRAKE_HAND_FORM_RED_BACK_TO_ITS_MAKER`.

## Limits

- **SMALL_LANE_MAX = 20** (a publish with 19 or fewer selected pipeline tests is small). Danger: a publish with many
  tests outside the tree-check slots lets the per-check line fill with one publish's checks, and the wide queue the
  slots exist for comes back as a queue at the check line. Evidence: on 2026-12-02 the publishes with 1 to 11
  pipeline tests held a slot 1.5 to 4.6 minutes; the next size up held 190 or more tests and 18 to 49 minutes
  (`design/specs/2026-12-02-publish-wait-measured/measurement.md`, measurement 1). No publish of the window selected
  12 to 189 tests, so any count in that gap splits them the same way; 20 is the page's suggestion.
- **text_n() = 4 independent trees** (`PUBLISH_TEXT_TREES` overrides; 1 on a machine with `PUBLISH_TEXT_IN_SLOT`).
  Danger: each tree is a full checkout, 5.4 GB on Archmagi (`du`, 2026-12-02), and trees stay for good; more trees
  fill the disk under the disk floor (`slot_allocator.ops.disk_brake_free_gb`). Four trees are 22 GB with 382 GB free
  on `/`. Need: the measured window had 36 small publishes in 24 hours, about 3 minutes each, and up to 3 that started
  within 6 minutes of one another (16:35 to 16:36, 21:06 to 21:12; ESTIMATE from measurement 1).
- **The refresh's batch is 6 tests**, the door's own pool (`_run_tree_checks`), and the load line is read before each
  batch. Danger: a refresh that keeps running after the load crosses the line adds its checks to a busy machine and
  slows the publishes. Each check also waits for a check slot (`treecheck_slots.check_slot`).
- **`rm-verifier.slice`: `CPUQuota=400%`, `MemoryMax=8G`.** Danger: the verifier takes the processors or memory that
  the publishes' checks need. Evidence and arithmetic: beside the numbers in `src/RimMandrake/Utils/systemd/rm-verifier.slice`.
- **`VERIFIER_MAX_WORKERS = 3` and shared `verifier.lock`** (`door_reads_refresh.py`, `tip_check.py`). Danger: running
  both verifiers at 6 workers each (12 concurrent checks) inside `rm-verifier.slice` (`CPUQuota=400%`, `MemoryMax=8G`)
  caused 85.5% CFS throttling, 4.27M `MemoryMax` hits, and 8–14 throttled tasks in `/proc/loadavg`
  (`design/specs/2026-12-06-archmagi-load/measurement.md`). Evidence: one verifier at a time with at most 3 concurrent
  checks fits the 4-core / 8 GiB slice without throttling or swap thrash.
- **The refresh tree is one more kept tree** (`rm-treecheck-refresh`, 5.4 GB on Archmagi). Danger: disk, as above.
