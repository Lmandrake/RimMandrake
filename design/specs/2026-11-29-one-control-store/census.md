# Census: every place that sets reality for the two pipelines

This file holds the long tables under `options.md`. Item:
`RIMMANDRAKE_DESIGN_ONE_CONTROL_STORE_OPTIONS_WITH_COSTS_BOTH_PIPELINES`. Measured on Sun 2026-11-29, 6:14 PM to
6:35 PM PST, in a helper clone at commit `6e220c9c91`. Nothing was changed.

Each number carries one of three marks. MEASURED: an instrument read it, and the method is named. ESTIMATE: computed
from measured parts. UNMEASURED: nobody could look, and the line says where the look stopped.

## Methods and their limits

- **Git history.** One pass of `git log --since='2026-11-15 18:00 -0800' --no-merges --name-only` gave 25,766 commits
  with their paths [MEASURED]. Every count of commits per file comes from that pass.
- **Kind of each settings commit.** For each commit of a settings file, the JSON before and after was loaded and
  flattened to dotted keys. A commit is a steering act when only values of existing keys changed. A commit is a shape
  change when a key was added or removed. A list counts as one value, so a new row in a list reads as a value change.
- **The control store.** `~/.local/state/rimmandrake/control/control.db` was opened read-only (`mode=ro`).
- **Publish records.** `./publish` keeps a job folder per run under `<clone>/.git/publish-jobs/` since 7:23 AM PST
  2026-11-29. 78 records were on disk, in five clones [MEASURED]. A helper clone that was returned takes its records
  with it, so the 78 are the runs of the clones that still exist. No older publish log exists.
- **Refusals of 7 days.** A literal search of the Claude transcripts changed since 6:15 PM PST 2026-11-22
  (2,774 files under `~/.claude/projects` on Archmagi, 0 unreadable). SteveDesktop's transcripts were not searched;
  they held 22 more conflicts and 5 more push races in this window (`conflicts_remeasure.md` §1). The search takes each tool result that holds `REFUSED` and
  one of five publish texts. One row is one distinct refusal text. This run's own transcript is left out.
  - The count is a floor. A run that read its publish through `tail` or `grep` and cut the `REFUSED` line is not
    counted. Two such refusals of today are known from the job records (4:21 PM and 4:50 PM PST).
  - A retry that printed the same text again counts once.
  - The same search found 7,568 distinct `PUBLISHED <sha>` lines. That is the count of landings that runs saw.
- **Door selection.** The checks that a change would run were computed with `publish.py`'s own functions
  (`runs_no_tree_check`, `text_only`, `pipeline_selection`, `door_reads.relation`), read-only, at `6e220c9c91`.
  Nothing ran. The real door also reads which paths a change adds or deletes; this computation passed none.
- **Live reads of selftests.** Two looks. First: the door's read records (`/home/mandrake/rm/door-reads`, one record
  per test of its last green run) name each repo file that the test loaded. Second: a literal search of the test
  sources. Neither look sees a read of the outside world that happens inside the code under test. So each count is
  a bound, and the table says which.
- **Spend basis.** 959 detached runs that ended in the last 7 days carry their spend in weighted tokens
  (`D:\ClaudeWork\rimmandrake\dispatcher\detached\*.json`, field `tokens`, unit `weighted_v2`) [MEASURED].

## Table 1: what the control store holds today

The store is one SQLite file, commanded by `./pipe`. Design Version 0.1.0, built 2026-11-18.

| table | rows | what it decides | who writes |
|---|---|---|---|
| `switches` | 19 | on or off, by scope: all, mod, stage, item, family, role, game. Two layers: `control` and `owner` (his holds, 8 rows) | `./pipe on/off/stop`, `mod_owner_hold.py` |
| `acts` | 368 | the record of every act: who, when, why, his words, before, after | every write |
| `runs` | 1,988 | every admitted launch of both pipelines | `control.launch_unit` |
| `stops` | 94 | stop orders for live runs | `./pipe stop` |
| `voids` | 65 | runs whose charges were given back | `./pipe void`, the tick |
| `refusals` | 457 | launches that the store refused | `control.launch_unit` |
| `adjustments` | 7 (6 live) | per-mod counts and limits: `fixer_runs`, `steward_runs`, `blind_cycles` | `./pipe set/add/reset/limit` |
| `reservations` | 2 | a consumable held for a run | the launch |
| `grants` | 0 | more of a consumable for a mod | `./pipe grant` |
| `queue` | the table does not exist in the live store | the advancing order of the mods; no `./pipe queue` act was ever made | `./pipe queue` |
| `mod_models` | 0 | a mod's builders pinned to a model | `./pipe model` |
| `faults` | 1 | the system-fault meter | the settlement |

All rows MEASURED, 6:16 PM PST 2026-11-29. A second read at 6:40 PM PST found 1,991 runs: three were admitted between.

- Acts by kind: off 140, on 128, stop 45, account_end 11, void 10, import 9, hold 8, escalate 5, limit 4, undo 3,
  reset 2, model 2, set 1 [MEASURED]. First act 2026-11-18, last 2026-11-29: 368 acts in 11 days, about 33 a day.
- Writers: `BENCH@Archmagi` 352, `mandrake@Archmagi` 16 [MEASURED].
- Both pipelines already launch through the store. `control.launch_unit` has 13 callers outside tests, and
  `detached_helper.py` (the launcher of the Workshop Pipeline) is one of them [MEASURED, a search for `launch_unit(`].
- The store holds no setting of the Workshop Pipeline, and no setting of the Maturation Pipeline that is not per mod.
- Every one of the 1,991 runs in Archmagi's store was admitted on Archmagi (`host` column) [MEASURED]. SteveDesktop
  has its own store, which admits the detached runs that SteveDesktop launches (`conflicts_remeasure.md` §5). Families: detached 1,410, role 397, left_open_continue 89,
  cert_rerun 42, codex_lane 27, game_deploy 23, three others 1 each.
- A test process never reaches the live store: `control.db_path()` gives it an empty store of its own [MEASURED, read
  of the code].
- Code that also runs on SteveDesktop (`infrastructure/stevedesktop/`, `src/RimMandrake/Utils/testq/`) names these
  settings files: `mod_owner_hold.json` 9 times, `maturation_dispatch.json` 4, `slot_rules.json` 4,
  `ops_watch_rules.json` 2, `host_work_switch.json` 1, `dispatcher_schedule.json` 1 [MEASURED, a literal search].
- One SSH round trip from Archmagi to SteveDesktop took 1.7 to 2.05 s [MEASURED, 3 calls of `ssh stevedesktop true`,
  6:40 PM PST 2026-11-29]. The other direction is UNMEASURED.
- A copy of every act goes to git: `infrastructure/state/control/acts.jsonl`, written by `rm-control-acts-export.timer`
  (`design/specs/2026-11-19-control-acts-export/boundary.md`).

## Table 2: every other place that sets reality

"Setting" means that someone changes the value to steer the fleet. "Definition" means that the value describes what
the code is, and changes with the code. "Mixed" means that one file holds both.

### Settings and mixed files in git (a change needs a publish)

Paths are under `src/RimMandrake/`. The last three columns are MEASURED from the 14-day git pass.

| file | what it decides | pipeline that reads it | writer | commits in 14 days | steering acts | shape changes |
|---|---|---|---|---|---|---|
| `rimflow/list_dispatch.json` | Workshop Pipeline: on or off, two pauses with his words (code review, game work), the advancing mods of the game-work pause, slots (`max_live`), SteveDesktop slots, the machine load line, bundle sizes, run caps, the Codex lane | Workshop. The Maturation Pipeline and every hand launch read its load line | a hand edit by the Conductor, and runs | 38 | 13 | 18 |
| `rimflow/maturation_dispatch.json` | Maturation Pipeline: on or off, the advancing list, slots, run caps, the stage ceiling, runs per visit, the games, stage hosts | Maturation | a hand edit, and runs | 17 | 7 | 4 |
| `rimflow/mod_owner_hold.json` | his holds on mods. The file is the published mirror of the store's `owner` layer, and readers merge the two | both | `mod_owner_hold.py` | 5 | 3 | 0 |
| `rimflow/host_work_switch.json` | which machine takes pipeline work only | the SteveDesktop test lane, Workshop | `host_work_switch.py --publish` | 2 | 1 | 0 |
| `rimflow/raid_pause.json` | raid tests paused, and the allow list | Maturation Stage 6, the test lane | `raid_pause.py` | 3 | 0 | 1 |
| `rimflow/red_dispatch.json` | the red-fix lane: on or off, slots, launches per night, caps | Workshop side lane | a hand edit | 1 | 1 | 0 |
| `rimflow/quiet_scan.json` | the quiet-file scan: on or off, age, files per run, cap | Workshop side lane | a hand edit | 3 | 1 | 0 |
| `rimflow/dispatcher_schedule.json` | the Dispatcher: which role runs, seat wakes and their caps, login watch, seat restart, account pick | the role schedule (both) | a hand edit, and runs | 22 | 15 (13 are rows of `roles`) | 4 |
| `Utils/slot_rules.json` | the slot allocator: totals, caps per run family, the disk floor, the lent-account lines | both | runs | 9 | 0 | 6 |
| `rimflow/run_rules.json` | warm clones, the Test Pilot trigger, live proof rules | both | runs | 6 | 0 | 4 |
| `rimflow/testing_policy.json` | test tunables | both | runs | 4 | 2 | 2 |
| `rimflow/item_exam.json`, `rimflow/stage_dispute.json` | mode off, shadow or live of two checkers of the retired Relentless family | neither pipeline of today | a hand edit | 2 each | 0 | 0 |
| `rimflow/owner_pause.json` | his content pause of 2026-11-05, lifted 2026-11-06 | read by `run_store.py` only | a hand edit | 0 | 0 | 0 |
| `rimflow/alarm_routes.json`, `Utils/ops_watch_rules.json` | alarm routes and thresholds of Operations | Operations | runs | 19 and 34 | 17 and 22 (new list rows) | 2 and 6 |

- Steering acts through the files of the two pipelines and their side lanes in 14 days: 37 file changes in 34
  distinct commits [MEASURED: `list_dispatch.json` 13, `switching_plan.json` 9 (deleted 2026-11-27),
  `maturation_dispatch.json` 7, `mod_owner_hold.json` 3, `testing_policy.json` 2, three files 1 each].
  - In the 11 days since the store began (2026-11-18): 31 file changes in 28 commits, under 3 a day. The store took
    368 acts in the same 11 days, about 33 a day.
  - Not in the 37: 15 value changes of `dispatcher_schedule.json` (13 are new rows of `roles`) and 39 of the two
    Operations files (new rows of `routes` and `targets`). A new row in a list is a registry edit, not a steering act.
- Values that changed most: `max_live` of the mods 5 times; the advancing mods of the game-work pause 3 times; the
  load line 3 times; the SteveDesktop slots 3 times; the code review pause 2 times [MEASURED].
- Conflicts on these files in 7 days: `list_dispatch.json` 1 (5:02 PM PST 2026-11-29). No other settings file
  conflicted [MEASURED, a floor].
- One steering act was put back by hand: the load line, at 11:34 AM PST 2026-11-29 (table 3). No subject of the 213
  settings commits says revert; a search of subjects cannot see a quiet restore, so the count of restores is a floor.

### Stores outside git (a change needs no publish)

| store | what it decides | who commands it |
|---|---|---|
| `~/.local/state/rimmandrake/control/control.db` | table 1 | `./pipe` |
| `~/.local/state/rimmandrake/account_plan/plan.json` | the account order, the leave lines, account holds | `./acct` (its own one-line surface, built 2026-11-24) |
| `~/.claude-accounts/` (`machine.json`, `DISARMED`, `live.json`) | which account this machine is on; whether the switch is armed | `claude-account`, the account plan |
| the per-game driver locks | who drives each game; his OWNER hold | `game_lock.py`, `rimflow bridge`, `./bridge` |
| the game state | up, down, loading | `./game` (a ledger event) |
| systemd units | which timer runs, and when | `systemctl`, `timers_guard`, `ops_clocks.py` |
| `/home/mandrake/rm/.treecheck-slots`, `.check-slots`, `.publish-push.lock` | how many door checks run at once (2 tree-check slots in code) | `publish.py` |
| `D:\ClaudeWork\rimmandrake\dispatcher\maturation\state.json` | the tick's own books: counts per mod and run | the tick |

So three one-line command surfaces exist today: `./pipe`, `./acct` and the game tools. Each has its own store.

### State in git by ruling (not a setting)

- The work list: `infrastructure/state/ledger/events/*.jsonl` (the rimflow ledger). A `block` or a `wait` steers the
  Workshop Pipeline. It lands through a door with no check, in 9 to 68 s (table 6).
- Each mod's own state: `design/concepts/<Mod>/version/` (the version, the stage, the test table, the small list).

### Definitions and registries in git (they change with the code; no option moves them into a control store)

These are the files that changed most. They are lists that a run must add a row to when it adds code.

| file | what it lists | commits in 14 days | refusals in 7 days that name it |
|---|---|---|---|
| `src/RimMandrake/Utils/pipeline_tests.json` | every pipeline file and every pipeline test | 254 | 5 conflicts |
| `infrastructure/state/judge_calibration.json` | one generated row per judge brief, keyed by the brief's hash | 178 | 21 conflicts, 19 red checks |
| `src/RimMandrake/Utils/could_not_look_allowlist.json` | the places that the could-not-look lint allows | 50 | 55 red checks of its lint |
| `src/RimMandrake/Utils/boundary_pages.json` (before 2026-11-29 a table inside `boundary_check.py`) | each boundary page and its test file | 47, and 168 of `boundary_check.py` in 7 days | 14 conflicts on `boundary_check.py`, 21 red checks |
| `src/RimMandrake/Utils/time_budgets.json` | every time budget that stood on 2026-11-24 | not counted | 27 red checks of its lint |
| `src/RimMandrake/Utils/failure_counter_list.json` | counters that need no failure class | 10 | 7 red checks |
| `src/RimMandrake/Utils/publish_tree_checks.json` | the whole-tree checks of the door | 20 | 0 |
| `src/RimMandrake/Utils/call_deadline_allowlist.json` | calls that need no deadline | 8 | 8 red checks |

All counts MEASURED from the 14-day git pass and the 7-day refusal search.

## Table 3: how often each settings file changed

See the last three columns of the first table of table 2. Who made each commit: every commit carries the author
`Lukas Mandrake`, so git cannot tell a hand from a run [MEASURED: 25,766 of 25,766]. The subjects tell more: of the
13 steering commits of `list_dispatch.json`, 9 carry no item name and read as the Conductor's hand edits ("lane: ...").

One steering act, followed through [MEASURED, from the commit subjects of `list_dispatch.json`]:

| time (PST, 2026-11-29) | what happened |
|---|---|
| 6:25 AM | his order: lower the machine load line |
| 11:05 AM | the publish of the lower line is refused after 905 s: 2 pipeline tests pin the shipped value ("the shipped lane carries the machine line") |
| 11:34 AM | a commit puts the line back to 28: "the load line stays 28 until its tests move with it" |
| 3:41 PM | the lower line lands, with its tests changed (`RIMMANDRAKE_LOWER_MACHINE_LOAD_LINE_TO_ONE_PER_CORE_TESTS_PIN_TWO`) |

His order took 9 h 16 min to bind. The refusal itself took 905 s; the rest is the time until a run changed the tests.
This run did not measure what else the Conductor did in those hours. The same thing happened on 2026-11-18: a stop took 21 min 27 s to bind because a
test pinned the hold list (`design/specs/2026-11-18-pipeline-control-surface/00-problem.md`).

## Table 4: publishes that failed or were undone, 7 days

At least 337 refusals, from 6:15 PM PST 2026-11-22 to 6:15 PM PST 2026-11-29 [MEASURED, a floor]. Landings that
runs saw in the same search: 7,568 [MEASURED]. Commits on main in the same 7 days: 17,026, of which 10,987 changed
ledger shards only [MEASURED, git]. One row per refusal: `refusals_7d.md` beside this file.

| class | refusals | share | the largest parts |
|---|---|---|---|
| A red check that is a form lint: how the code is written or listed | 120 | 36% | `could_not_look_lint.py` 55, `selftest_time_budget_lint.py` 27, `selftest_retired_era_gone.py` 16, `selftest_call_deadline_lint.py` 8, `failure_counter_lint.py` 7 |
| A conflict with another writer | 101 | 30% | `infrastructure/state/judge_calibration.json` 21, `boundary_check.py` 14, `lane_sweep.py` 8, a mod's `polish.md` 6, `pipeline_tests.json` 5, the FlowWorks DLL pair 4, `list_dispatch.json` 1 |
| A red check whose test name the reader cut (class unknown) | 22 | 7% | the run read its refusal through a filter |
| A red behaviour test: a candidate real fault in the commit | 11 | 3% | 9 tests; `selftest_maturation_dispatch.py` 2, `selftest_steve_lane_sweep.py` 2 |
| A red check because a generated file in git was stale | 23 | 7% | `selftest_calibration_rows_current.py` 19, `selftest_modledger_tree.py` 4 |
| The push-race limit: origin moved under every try | 22 | 7% | |
| A red check because a promise on a boundary page has no test | 21 | 6% | `boundary_check.py` |
| A red check because the test read live state | 5, and 2 more known from the job records | 2% | `selftest_guiding_prose.py` (machine load, 2 uncounted; a 120 s call under load, 2), `selftest_game_lock.py` (a 100 ms bar, 2), `selftest_work_bundle.py` (machine load, 1) |
| Mixed lint, page and stale file | 3 | 1% | |
| The publish lock of the clone was held | 3 | 1% | |
| Other | 6 | 2% | |
| A slot wait | 0 refusals | | a wait delays, it does not refuse: table 6 |

- 169 of the 337 refusals took the run's commit off HEAD ("this run's commit was undone") [MEASURED].
- The ticket `RIMMANDRAKE_FAKE_LOAD_IN_PROSE_SELFTEST_PUBLISH_UNDONE_TWICE` is the two uncounted rows of the live
  state class. Its fix is `1e94851af0` (5:29 PM PST 2026-11-29): five lines in `selftest_guiding_prose.py` and three
  in `guiding_prose.py` that give the launch door an idle load reading in the test [MEASURED, `git show --stat`].
- The class "a real fault in the commit" of the brief is split here. A form lint and an untested promise are real
  faults by the repo's rules, but they are faults of form. Only the behaviour tests (3%, and an unknown part of the
  7% with no test name) are candidates for a wrong result. This run did not read each one to say how many were real.

## Table 5: selftests that read the live machine

The door's two lists hold 330 distinct tests: 302 pipeline tests and 29 whole-tree checks, with one test on both
[MEASURED, `pipeline_tests.json` and `publish_tree_checks.json`]. The list excludes 2 of them as live. 291 of the 330
have a read record.

| kind of live read | count | what the count means |
|---|---|---|
| machine load | 188 of 291 | tests whose last green run loaded a module that can read the load (`detached_helper.py` 151, `maturation_restricted.py` 145, `list_dispatch.py` 49, `account_plan.py` 33, `ops_watch.py` 31, `machine_line.py` 24). An upper bound: a test that stubs the reading is in the count [MEASURED, door read records] |
| machine load | 3 | tests seen red from the live load in 7 days: `selftest_guiding_prose.py`, `selftest_work_bundle.py`, and `selftest_game_lock.py` through its 100 ms bar. A lower bound [MEASURED, table 4] |
| a wall-clock bar (a test that fails when a step is slow) | 4 | test sources that hold such a bar. A literal search; a lower bound [MEASURED] |
| time of day | 0 in the test sources | the code under test was not searched: UNMEASURED |
| a live account reading | UNMEASURED | 18 test sources name a live store path, but a comment or an override also matches |
| the network or `ssh` | UNMEASURED | 17 test sources name `ssh` or a network call; most hand in a fake |
| a live game | 2 excluded by the list; 8 test sources name the bridge or a game lock claim | whether each of the 8 reads a real game: UNMEASURED |
| the shipped settings files | `dispatcher_schedule.json` 45, `maturation_dispatch.json` 41, `list_dispatch.json` 31, `mod_owner_hold.json` 29, `alarm_routes.json` 25, `raid_pause.json` 18, `ops_watch_rules.json` 16, `slot_rules.json` 11, `red_dispatch.json` 10, `host_work_switch.json` 8 | tests whose last green run read the real file that steers the fleet [MEASURED, door read records] |

The last row is not a read of the machine. It is the reason that a steering act can turn a test red.

## Table 6: what a publish runs, by kind of change

Measured from the 78 job records of 2026-11-29, 7:23 AM to 6:16 PM PST. Times are the whole publish, start to end.

| what the change touches | records | refused | whole-tree checks | pipeline tests | seconds: least, median, most | longest slot wait |
|---|---|---|---|---|---|---|
| ledger shards only | 34 | 0 | 0 | 0 | 9, 16, 68 | 0 s |
| ledger with an item's prose move, or nothing to check | 12 | 0 | 0 | 0 | 9, 15, 35 | 0 s |
| text only (`.md` outside code folders) | 8 | 0 | 19 | 0 | 32, 51, 72 | 4 s |
| text only, where one pipeline test reads the file (`CLAUDE.md`) | 2 | 0 | 19 | 1 | 189, 190, 191 | 30 s |
| other code or data that is no pipeline file | 15 | 0 | 29 | 0 | 34, 59, 215 | 30 s |
| pipeline files, a narrow change | 1 | 0 | 29 | 2 | 116 | 8 s |
| pipeline files, a wide change | 6 | 4 | 29 | 173 to 216 | 626, 769, 1,074 | 390 s |

All rows MEASURED. All 6 wide records are the Conductor's own publishes from the bench clone. Six records of one
clone on one day do not give the fleet's typical time; they show what such a publish can cost.

**A change to one settings file alone.** No record of today is such a change, so this is computed with the door's own
functions at `6e220c9c91` [ESTIMATE]:

| the one changed file | door | whole-tree checks | pipeline tests by imports | pipeline tests after the read records | their listed seconds |
|---|---|---|---|---|---|
| `rimflow/list_dispatch.json` | ordinary | 29 | 278 | 125 | 1,109 |
| `rimflow/maturation_dispatch.json` | ordinary | 29 | 278 | 127 | 1,127 |
| `rimflow/mod_owner_hold.json` | ordinary | 29 | 278 | 116 | 1,077 |
| `rimflow/raid_pause.json` | ordinary | 29 | 278 | 113 | 1,085 |
| `rimflow/dispatcher_schedule.json`, `Utils/slot_rules.json`, `rimflow/alarm_routes.json`, `Utils/ops_watch_rules.json`, `rimflow/host_work_switch.json` | ordinary | 29 | 0 | 0 | 0 |
| for comparison: `rimflow/list_dispatch.py` (the code) | ordinary | 29 | 280 | 130 | 1,162 |
| for comparison: `CLAUDE.md` | text | 19 | 1 | 1 | 64 |
| for comparison: one ledger shard | none | 0 | 0 | 0 | 0 |

- The listed seconds are each test alone; the door runs tests side by side. The measured wall time for 176 to 206
  tests was 658 to 709 s [MEASURED, three records].
- A one-line change to `list_dispatch.json` runs about as many tests as a change to its code: 125 against 130.
- Only 31 tests read `list_dispatch.json` in their last green run (table 5). The door selects 125 because a read
  record decides only while every `.py` file that the test read is unchanged. Machinery changes 73 to 178 times a day
  (below), so most records are out of date, and the door falls back to the import list (278 of 280 tests).
- Five settings files are not in `pipeline_files`. A change to one of them runs the 29 whole-tree checks and no
  pipeline test, although 8 to 45 tests read them (table 5).

## How many runs change pipeline machinery in a day

Commits that touch a `pipeline_files` path, by Pacific day [MEASURED, the 14-day git pass]:

| day | commits | distinct named items | distinct machinery files |
|---|---|---|---|
| 2026-11-23 | 105 | 13 | 189 |
| 2026-11-24 | 178 | 95 | 279 |
| 2026-11-25 | 144 | 75 | 153 |
| 2026-11-26 | 144 | 80 | 184 |
| 2026-11-27 | 139 | 89 | 156 |
| 2026-11-28 | 129 | 73 | 133 |
| 2026-11-29 (to 6:15 PM) | 73 | 53 | 97 |

A named item is a ticket, not a run: one run can land several items, and one item can take several runs. So the table
gives the order of size, not a count of runs. The Conductor's figure "about eight runs changed pipeline machinery
that day" is still too low: 53 named items changed machinery on 2026-11-29 by 6:15 PM.

## Spend of one run

Detached runs that ended in the last 7 days, in weighted tokens [MEASURED, 959 run records]:

| model | runs | median | 75th percentile | 90th percentile |
|---|---|---|---|---|
| opus | 830 | 1.17 million | 2.07 million | 3.50 million |
| sonnet | 105 | 0.17 million | 0.31 million | 0.48 million |
| fable | 24 | 3.01 million | 6.05 million | 12.70 million |

The cost estimates of `options.md` take one build run as 2 to 3.5 million weighted tokens (opus, 75th to 90th
percentile), because a build with its tests and its page is a long run.

## Found, not fixed

Each line is a fault with a known fix that this run saw. This run changed nothing (his order of about 5:20 PM PST
2026-11-29).

- `publish.py` ran 176 pipeline tests for 709 s on a commit that it already knew could not land. Its first output line
  said that the replay stopped on a conflict in `list_dispatch.json`; the refusal came after the tests (job record
  `1796000565985034032-3610512` in the bench clone, 5:02 PM PST 2026-11-29). Fix: refuse on the conflict first.
- `publish.py` compares the FAIL lines of a red test with the FAIL lines on origin. A FAIL line that carries a live
  reading (the load numbers) is never equal, so "red on origin/main too" still refuses (the two records of
  `selftest_guiding_prose.py`, 4:21 PM and 4:50 PM PST 2026-11-29). Fix: compare the names of the failed cases, not
  the whole lines. A change can still make a red test worse, so a new failed case must still refuse.
- `selftest_list_dispatch.py` and `selftest_work_bundle.py` read the shipped `list_dispatch.json`, and one case pinned
  its value (table 3). 31 tests read that file. Fix: a test loads a fixture, never the file that steers the fleet.
- `rimflow/owner_pause.json` says that the retired `relentless.py` reads it once a tick. That retired module is gone. Only
  `run_store.py` names the file. The file holds a pause that was lifted on 2026-11-06.
- The advancing order has two homes in code: `advancing` in `maturation_dispatch.json` and the `queue` table of the
  store. The live store has no `queue` table, so the file decides today. His holds have two homes:
  `mod_owner_hold.json` and the `owner` layer of the store, and each reader merges the two.
- `dispatcher_schedule.json`, `slot_rules.json`, `alarm_routes.json`, `ops_watch_rules.json` and
  `host_work_switch.json` are read by 8 to 45 pipeline tests but are in no `pipeline_files` glob. A change to one of
  them runs none of those tests at the door.
