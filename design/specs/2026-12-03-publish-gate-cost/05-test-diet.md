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
| parts 2 to 5: five more fast tests, two more background rows | **52** | **688** | **29,017** |

All rows are ESTIMATE: a replay of the selection, costed by measured seconds. The cut is 29% of the tests and 64% of
the pipeline-test seconds of a median wide publish. For scale (MEASURED, door records of the same 35 publishes): the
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

## For the Conductor

- **Your veto: `selftest_conductor_authority.py` left the door.** It guards the ruling
  `CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`. What a late red can let through: a few hours in which a newly landed gate
  refuses a Conductor act. To undo: delete its `background` key
  (`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_conductor_authority.py.json`).
- **The next speed lever, not done here: 66 more tests read the live ledger** through production readers
  (`diet/tests_that_read_the_live_ledger.txt`). Each one costs about 2 s for each ledger read, and its result depends on
  live state. The repair is the call to `own_world` at the start of each test, then one planted fault per test. The 9
  tests done here kept every case. The largest left: `selftest_seat_restart.py` (32 s), `selftest_detached_helper.py`
  (32 s), `wake_his_words_accept.py` (30 s), `selftest_offline_stage_road_back.py` (29 s), `selftest_one_mod_rule.py`
  (29 s). A next run can take the list whole. A door-wide default (the door runs every pipeline test on an empty ledger
  unless the row asks for the real one) would cover them all, but it changes the code path of every test at once.
- **Records of older code still select.** `door_reads.observed_input` reads up to 16 records of a test, of any code
  version. Reading only the newest record cut the replay by 4% (1,927 to 1,846 test-seconds, ESTIMATE). The newest
  record can come from a candidate that never landed, so this is a selection-safety call, not taken here.
- **Promise tests of a finished migration.** `selftest_control_settings.py` keeps the migration-time promises of
  group 3 (`t_each_group_3_step_shows_equal_decisions_before_it_lands`, 10 s; `..._has_a_tested_undo`) on
  `2026-11-29-one-control-store/boundary.md`. All seven steps have landed. Retiring those promises is a change to the
  page. It is not done here.
- **A test gap, not filed:** in `list_dispatch.host_facts`, the host's own count of live runs (`run_host.live_units`)
  has no case. A plant that ignored it stayed green. Polish line on `2026-11-23-list-dispatch/polish.md`.
- **A pre-existing red, not this work:** `rimflow/acceptance/guard_judge_certificate_accept.py` is 14 of 18 on the
  parent commit too ("CLI: a certifying mod exits 0").
