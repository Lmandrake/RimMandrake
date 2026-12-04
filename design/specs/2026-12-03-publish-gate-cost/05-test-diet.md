# The test diet of the publish gate (2026-12-04)

Item `RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED`. The owner's words (2026-12-03, about 10:35 PM PST):
"There have got to be some tests we can pull out of the publish checking. It seems so gratuitous that we're choking on
our own testing... Please look at them to consolidate, compress, remote redundant and correlated, and otherwise reduce
the testing burden."

## The result

| after | tests selected, median | test-seconds, median | test-seconds, all 35 |
|---|---:|---:|---:|
| before (the selector of every publish since B1, today's records) | 73 | 1,927 | 71,856 |
| part 1, scope: preflight and builder.md reads | 60 | 1,653 | 58,782 |
| part 1, scope: the read hook aims git children right; first background row | 54 | 1,254 | 47,259 |
| part 2, speed: tests stop reading live state; two whole-tree runs leave the settings test | 54 | 771 | 33,183 |
| parts 2 to 5: five more fast tests, two more background rows | 52 | 688 | 29,017 |
| part 2, batch 3: seven more tests read a ledger of their own | 52 | 647 | 27,101 |
| part 2, batch 4: nine tests drop work no case needs; `control.call_sites` prefilter | 51 | 437 (515) | 19,513 (21,496) |
| part 2, batch 5: ask_lane, time-budget lint scope, scene row lint | 51 | 386 (453) | 18,253 (20,173) |
| part 2, batch 6: the launch reader's word filter | 51 | 373 (440) | 17,808 (19,731) |
| part 5, batch 7: the settings reader checks join their background row | **51** | **373 (430)** | **17,465 (19,212)** |

All rows are ESTIMATE: a replay of the selection, costed by measured seconds. The cut is 30% of the tests and 81% of
the pipeline-test seconds of a median wide publish (78% by the conservative figures in brackets). A figure in brackets
keeps each test of that batch at its door median, scaled by its own after/before ratio measured alone; the figure
before it uses seconds measured under the read hook, six tests in parallel (`diet/seconds_after_speed.json`). For scale (MEASURED, door records of the same 35 publishes): the
whole-tree checks took a median of 140 s, and the pipeline tests as they ran took a median of 2,280 s.

### How the replay measures

- The 35 publishes: the newest wide publishes of both machines' door records (`lane` wide, at least `SMALL_LANE_MAX`
  pipeline tests selected, a recorded delta), 2026-12-03 6:07 PM to 10:34 PM PST. The list: `diet/pinned_35.json`. The
  records: `diet/archmagi_publish_door.jsonl.gz`, `diet/stevedesktop_publish_door.jsonl.gz`.
- The tool: `diet/replay_diet.py`. It runs `publish.pipeline_delta`, the door's own selector, on each recorded delta
  with this tree's registry and a read store. It costs each selected test at its median seconds in Archmagi's door
  record, or at the seconds in `diet/seconds_after_speed.json` for a test that this work made faster. Those seconds
  were measured with the read hook on and six tests in parallel, like the door.
- After a change to what a test reads, the replay uses fresh records of that test, made at the change (an overlay
  store). On a machine, the door keeps up to 16 older records of a test (`door_reads.TREES`) and reads them all, so
  the full saving of a read cut arrives as the refresh and the publishes replace those records.
- The "before" row needs the machine's read store as it was on 2026-12-03, so a later rerun gives a slightly
  different number. The "after" rows rerun from the frozen files and fresh records.
- The 35 publishes of the earlier replay (`2026-12-01-publish-door-delta/replay-2026-12-03.md`, median 170) came
  before B1 and have no recorded delta in the door records. So this replay uses the newest 35 that have one.

## What the questions of the brief found

- **The `seconds` field of a pipeline test row** is one run measured when the row was added (2026-11-15 for most).
  Nothing at the door reads it. It is a stale measurement, not a budget: the 348 rows with door readings sum to 2,571 s
  in the field and 3,729 s in the door's medians.
- **A row with no `inputs`.** Since B1, a row's `inputs` only add to its selection. Its recorded reads select it. A row
  with no record is not selected at the door, and the refresh runs it at the tip. So a missing `inputs` field costs
  nothing. The cost was in what the tests read.
- **Where the selections came from.** In the 35 publishes, most selections came from reads that no case needed: a git
  child of a fixture that the hook took for a read of this repo, a role text read at import, a whole-tree listing for a
  ticket with no paths, and censuses of the whole tree. The seconds came from tests that read live state: the whole
  ledger on every simulated tick, every detached run record on the Windows drive, and SteveDesktop over ssh.

## What changed, by part

Commits on main (each says what ran): `d161ba2d5d4` scope, `2b7a2a30452` hook and background rows, `c7204e0a362`
settings test, `47890ef16d7` and `460cf330d91` speed, `9f11e3ba23d` moves, `9a531c558a7` this page. The fresh read of
the landed code (sealed, 2026-12-04 1:00 AM PST) passed `selftest_maturation.py` and `selftest_settings_legacy_readers.py`
and repaired two things in `061131db2cb`: the read hook now also counts a Python child that drops
`RM_DOOR_READS_ROOT` as unhooked, and the settings test gained a timed-switch case in its snapshot test.

### Part 1, scope (no row changed; fresh records of 174 and then 29 tests whose records held these reads)

- `ticket_preflight.py` lists the tracked paths only for a ticket with a `file:` or `new:` line. Every test that
  files a ticket in a fixture (28 tests) had listed the whole tree, and so every added file selected them.
- `maturation.py` reads `OFFLINE_MODEL` and `FRESH_JUDGE` from `roles/builder.md` on first use, not at import, and
  `maturation_autonomy.offline_close()` builds its text on first use. 150 tests read builder.md at import.
- The door's read hook (`door_reads_hook/sitecustomize.py`) aims a git child by `--work-tree`, else `--git-dir`, and a
  clone by its source when no argument of the clone lies in the tree. The publish selftests' fixture doors had
  recorded a whole-tree listing of this repo. Page promise text: `2026-11-26-door-reads/boundary.md`.

### Part 2, speed (10 tests faster, measured alone or 5 to 6 in parallel; same case counts; each red on a plant)

| test | before | after | where the seconds went |
|---|---:|---:|---|
| `selftest_list_dispatch.py` | 253 s (door median) | 12 s | the live ledger each tick; SteveDesktop over ssh each tick |
| `selftest_maturation_dispatch.py` | 200 s (alone) | 27 s | the live ledger each tick; the live run records |
| `selftest_maturation_autonomy.py` | 155 s (door median) | 2 s | the same |
| `selftest_control_settings.py` | 158 s (door median) | 76 s | a second run of another registered test (33 s); a real-tree census (77 s) |
| `selftest_mod_model_pin.py` | 110 s | 21 s | the live ledger |
| `selftest_one_live_run_per_mod.py` | 104 s (door median) | 1 s | the live ledger |
| `selftest_holder_live_brief.py` | 103 s | 1 s | the live ledger |
| `selftest_pipeline_pause.py` | 102 s | 12 s | the live ledger |
| `selftest_lane_sweep.py` | 74 s | 50 s | the live ledger |
| `selftest_live_kinds.py` | 56 s | 35 s | the live ledger |

The common repair is `selftest_maturation.own_world(tmp)`: the process reads an empty ledger and an empty run-record
folder of its own. A case that needs a ledger or a record writes its own.

### Part 2, continuation (2026-12-04, batches 3 to 5; each test red on one planted fault, then restored)

Commits on main: `26e566132c6` (batch 3), `133023a5a54` (batch 4), `2165a2efdb8` (batch 5), `86d0f1f3ffc` (batch 6). Seconds MEASURED alone,
the HEAD copy and the change run side by side in one parallel batch; same verdicts and case counts.

| test | before | after | where the seconds went | the planted fault that turns it red |
|---|---:|---:|---|---|
| `selftest_guiding_prose.py` | 54 s | 19 s | the live ledger (`detached_helper.order_hold`) | `check_text` finds no faults |
| `selftest_one_mod_rule.py` | 16 s | 2.4 s | the live ledger and run records | `one_mod_gate` admits every mod |
| `selftest_offline_stage_road_back.py` | 21 s | 0.8 s | the same; a HEAD copy also went red once on the live `pipe off game:ArchBig` | `game_takeable` true at Stage 3 |
| `selftest_game_deploy_unit.py` | 17 s | 10 s | the live ledger | the deploy unit renamed |
| `selftest_pipeline_control.py` | 14.8 s | 12.2 s | the live ledger (the rest: two tree censuses) | "=>" printed for "->" |
| `selftest_effort_ladder.py` | 11.1 s | 11.6 s | no change: a tree census, not the ledger | Opus table effort xhigh |
| `selftest_spend_blind_agents.py` | 14.4 s | 2.4 s | the live Pyrelands in-game brief: 81 git calls; now the fixture mods | an in-game brief line "Spend what is left." |
| `selftest_new_machinery_review.py` | 35 s | 0.7 s | `git log -1 origin/main -- <path>` for fixture paths that never existed: a walk of the whole history, 8 times | `holds` returns 0 |
| `selftest_fresh_reader.py` | 40 s | 0.6 s | the lane brief ran `list_effect.py`'s real tests, twice | the lane's reader block empty |
| `selftest_boundary_check.py` | 22 s | 2.4 s | the legacy import-closure selector over all 370 rows; now `publish.pipeline_delta` on an empty read store | the row without its `boundary.md` input |
| `selftest_publish_delta.py` | 24 s | 16.5 s | the import closure of each tree check, built again for each of 8 cases | `tree_selection` ignores the import graph |
| `selftest_work_starters_census.py` | 28 s | 18 s | `start_calls` of every file, again in each of 7 censuses | `start_calls` finds nothing |
| `selftest_account_plan_sweep.py` | 30 s | 18 s | two plant runs swept every region; the check reads one | the sweep never flags FALSE_PENDING |
| `selftest_control.py` (+ `control.call_sites`) | 53 s | 42 s | `call_sites` parsed every .py; now only text that holds "systemd" (new case: a split literal) | the filter on "systemd-run" |
| `selftest_control_settings.py` | 45 s | 30 s | `setting_readers(ROOT)` scanned twice; a 10 h stale-copy simulation (now 4 h) | `setting_readers` yields nothing |
| `selftest_maturation_dispatch.py` | 29 s | 17 s | `ops_watch.c_maturation` read the live user journal (journalctl) 5 times | the idle reading 0 |
| `testq/selftest_ask_lane.py` | 33.5 s | 0.5 s | `modset_builder.scan`: about 4,100 `About.xml` on the Windows drive, 3 times | `ask.py` never says HOLD |
| `selftest_time_budget_lint.py` (+ `time_budget_lint.scope_files`) | 10.5 s | 3.5 s | 27 million fnmatch calls; now one compiled pattern (new case: equal to fnmatch on a sample) | the patterns lose their end anchor |
| `selftest_scene_library.py` | 12.3 s | 1.9 s | the row lint parsed every tracked .py | a planted scene with `def row` and a bare `scene.judge` is found |
| `selftest_launch_permissions.py` (+ `launch_permissions.read_one4`) | 16.6 s | 6.0 s | the MAYBE regex on about 8,100 files; now a substring test first (new case: every MAYBE form holds a word); a second tree scan in the live case | BOUNDED left out of the words; a failed look moves the reading |
| `selftest_effort_ladder.py` (no change) | 10.1 s | 7.2 s | its census reads through the same launch reader | (unchanged test) |

`selftest_maturation.py` reads no ledger (its 16 s are its four mode children); it stays on the list of ledger readers
only because no case was changed. The fresh read of the three batches (sealed 2026-12-04 2:26 AM PST, commit
`e4c2915cae6`) passed 5 files and closed 9 test gaps and 1 test fault in the read files. `control.py`,
`time_budget_lint.py` and `selftest_control.py` carry older FLAGGED marks, so no second read was made of them; their
weekly examination reads them (`code_review_status.py list --flagged`).
A second fresh read (batches 6 and 7, sealed 2026-12-04) passed `selftest_settings_legacy_readers.py` and closed
one test gap in `selftest_control_settings.py` (a conditional fallback before a final raise; `40d15eb35d1`).
`launch_permissions.py` and its selftest carry older FLAGGED marks.

### Part 3, merge

- `selftest_control_settings.py` ran `selftest_work_starters_census.py` whole inside its own promise test. That file
  is its own row, selected by the same changes. The promise test now checks the row (present, not background, inputs
  that cover every `rimflow/` and `Utils/` module).
- That check found a fault in the census row: its globs `rimflow/**/*.py` and `Utils/**/*.py` missed the modules at
  the top of each folder under fnmatch. The globs are now `rimflow/*.py` and `Utils/*.py`.
- No other pair qualified. `selftest_scene_library_no_litter.py` reruns `selftest_scene_library.py`, but a fold is not
  equivalent: the fixture folders go at process exit, so only a child run sees litter. It moved instead (part 5).
- Tests that always went red together in the record: the reds in the window were standing reds on main
  (`00-problem.md`), not pairs of one promise. No merge came from them.

### Part 4, retire

Nothing was deleted. No row names a missing test file, and no row's `inputs` glob matches nothing. All 17 item
acceptance scripts that the 35 publishes select are 1.5% of the remaining test-seconds together. No single one reaches
the stop line (1% of a median publish).

### Part 5, move (new row kind `background`)

A row with `background` (the harm that it guards and why a red found at the tip is cheap) leaves the door. Only an
edit of the test or its row, or a refresh red on a touched path, selects it there. `door_reads_refresh` runs it at the
tip like every row and raises the door alarm on a red. Promise `a_background_row_leaves_the_door` on
`2026-12-01-publish-door-delta/boundary.md`.

| row | seconds | the harm, and why late is cheap |
|---|---:|---|
| `Utils/scene_library_mutants.py` | 127 | the scene library test loses power against one of 45 plants; the library test itself still runs at the door |
| `rimflow/selftest_settings_legacy_readers.py` (new; the real-tree census of the settings test) | 64 | a module reads a migrated setting from its old file; the repair is one change to `setting()` |
| `Utils/selftest_scene_library_no_litter.py` | 14 | litter that slows the scratch reap builds over a day of runs |
| `rimflow/selftest_conductor_authority.py` | 42 | a gate refuses the Conductor's act, or a rule file drops the ruling; the first act shows it |
| the reader checks of `selftest_control_settings.py` (into `selftest_settings_legacy_readers.py`, `2fa45521570`) | about 3 at the door, and the test's selection: 35 -> 25 of 35 publishes | a landed setting reader calls a model or goes on with a value after `SettingMissing`; the repair is one reader |

## For the Conductor

- **Your veto: `selftest_conductor_authority.py` left the door.** It guards the ruling
  `CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`. What a late red can let through: a few hours in which a newly landed gate
  refuses a Conductor act. To undo: delete its `background` key
  (`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_conductor_authority.py.json`).
- **Your veto: the reader checks of the settings page left the door** (`2fa45521570`). What a late red can let
  through: a few hours in which a landed setting reader calls a model or falls back to a default. To undo: revert that
  commit.
- **Where part 2 stopped, and why.** What is left above the stop line (1% of a median wide publish, 6.9 s; door
  seconds, scaled where changed, times the selections in the 35 publishes, divided by 35) spends its seconds on its
  subject or waits for your call: `selftest_control_settings.py` 37 (its two migration-time cases, next bullet),
  `selftest_control.py` 37 (real systemd units of the control plane start and end), `selftest_publish_delta.py` 37 (real
  fixture publishes in git), `selftest_account_plan_sweep.py` 23 and `selftest_lane_sweep.py` 10 (the simulation is the
  subject; the reap children are the behaviour that the lane sweep simulates), `selftest_maturation_dispatch.py` 22
  (spread over many cases, none over 2 s), `selftest_work_starters_census.py` 13 (the census is the subject),
  `selftest_treecheck_slots.py` 12 (real publishes that hold slots; shorter holds risk a test that flakes).
  `selftest_door_reads.py` (door median 129 s) runs in 2 s alone: its door seconds are contention.
- **59 tests still read the live ledger** through production readers (`diet/tests_that_read_the_live_ledger.txt`).
  Each costs about 2 s for each ledger read, and its result depends on live state. The repair is the call to
  `own_world` at the start of each test, then one planted fault per test; it paid on 16 tests and on none of
  `selftest_effort_ladder.py` (its cost is a census). A door-wide default (every pipeline test on an empty ledger
  unless its row asks for the real one) would cover them all, but it changes the code path of every test at once.
- **Records of older code still select.** `door_reads.observed_input` reads up to 16 records of a test, of any code
  version. Reading only the newest record cut the replay by 4% (1,927 to 1,846 test-seconds, ESTIMATE). The newest
  record can come from a candidate that never landed, so this is a selection-safety call, not taken here.
- **Promise tests of a finished migration.** `selftest_control_settings.py` keeps the migration-time promises of
  group 3 (`t_each_group_3_step_shows_equal_decisions_before_it_lands`, 6 s alone; `..._has_a_tested_undo`) and
  `t_each_migration_step_keeps_every_launch_decision` (10 s alone, two lane sweeps of old file against store) on
  `2026-11-29-one-control-store/boundary.md`. All seven steps have landed. Retiring those promises is a change to the
  page. It is not done here.
- **A test gap, not filed:** in `list_dispatch.host_facts`, the host's own count of live runs (`run_host.live_units`)
  has no case. A plant that ignored it stayed green. Polish line on `2026-11-23-list-dispatch/polish.md`.
- **A pre-existing red, not this work:** `rimflow/acceptance/guard_judge_certificate_accept.py` is 14 of 18 on the
  parent commit too ("CLI: a certifying mod exits 0").
