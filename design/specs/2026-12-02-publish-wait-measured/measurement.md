# Where a publish of pipeline files spends its time

Item `RIMMANDRAKE_MEASURE_PUBLISH_WAIT_NINE_QUEUED_UP_TO_AN_HOUR`. Window: 2026-12-01 9:40 PM to 2026-12-02 9:40 PM
PST, on Archmagi. Measure only: no code, test, hook or setting changed.

## Where do the minutes go?

- A publish that runs pipeline tests waits for one of the two tree-check slots. That wait was 40 minutes at the
  median and 82 minutes at the most, over 32 publishes (MEASURED).
- Both tree-check slots were nearly full from 1:19 PM to 9:40 PM (MEASURED, lower bound: 924 of about 1,000
  slot-minutes).
- Most of that slot time went to a few wide publishes. Twenty-five holders of 20 minutes or more held 742 of the 924
  minutes (MEASURED, lower bound).
- A wide publish runs about 220 pipeline tests (median 219), one or two at a time, for about 24 minutes
  (MEASURED).
- Most of those tests did not need to run. The import graph names about 315 of the 342 pipeline tests for almost any
  change to a pipeline `.py` file. The read records then keep about 180 of them only because the record cannot
  decide. About 144 records were made on another version of a file, and 34 hold a read that the hook cannot see.
  Only 5 to 68 tests (about 14 at the median) read a path that the change touched (ESTIMATE, from a replay against
  today's records).
- The load line inside the slot makes the slot hold longer. After the slot fix `73d4b5b43cb9`, 103 of 117 readings
  allowed one check at a time, because the processors were only 30% idle at the median (MEASURED). More check slots
  would not help tonight: the machine was busy.
- A small publish waits as long as a wide one. Publishes with fewer than 100 pipeline tests waited 48 minutes at the
  median for 2.7 minutes of their own checks (MEASURED).

In one line: the minutes go to the queue for the two tree-check slots. The queue is long because each wide publish
holds a slot for about 25 minutes. It holds the slot that long because it runs about 180 tests that no record can
rule out, one at a time on a busy machine.

## The three changes that cut the most wait

### 1. Let a read record decide again when other files changed (cuts the wide holds)

- What: today a record made on another version of any file the test read answers "unknown", and the test runs. About
  144 of the about 220 tests of a wide publish run for that reason alone. Keep the records fresh off the door, with a
  run of those tests on origin/main when the machine has room. Or let such a record decide when the change touches
  none of the paths that the record read.
- Minutes saved: about 16 of the 24 minutes of each wide hold (ESTIMATE: 144 of about 220 tests). The long holders
  held 742 slot-minutes. They would hold about 250, and the slots would be about half full instead of full. Most of the
  40-minute median wait goes. ESTIMATE: 25 to 35 minutes per waiting publish.
- Risk: a change to an imported file can change what a test reads. A stale record then misses a test that the change
  breaks, and a red lands on main.
- The check that stops a bad landing: the refresh run on origin/main, red on that test, with the publish incident
  alarm. No such run exists today: pipeline tests are not in the nightly (`pipeline_tests.d/_config.json`
  `nightly: false`). The refresh variant keeps every test in the door and has no landing risk. Its cost is processor
  time on a busy machine.

### 2. Let a publish with few pipeline tests pass the tree-check slot (cuts the waits of small publishes)

- What: a publish whose selection is small (for example, under 20 pipeline tests) uses the independent lane, as a text
  publish does today. Each of its checks still waits for the machine's check line.
- Minutes saved: 14 such publishes waited 657 minutes in all, 48 minutes at the median, for 2.7 minutes of checks
  (MEASURED). They would wait only for check slots: a few minutes (ESTIMATE). That is about 45 minutes per small
  publish.
- Risk: more full checkouts at one time, so more disk work and room. The independent lane today has one tree, so a
  small publish would wait behind the other small publishes for it (`publish: waiting ... for the text tree`).
- The check that stops a bad landing: the same checks run, so the door still refuses a red. The per-check line
  (`treecheck_slots.check_slot`, `checks_n()` and the load cap) still bounds the load.

### 3. One wide publish per helper run (cuts the waits that runs make for themselves)

- What: a run lands its pipeline code once. Its notes, ledger lines and text land in between through the text lane,
  which takes no tree-check slot.
- Minutes saved: 16 of the 32 measured waits were a run's second or later wide publish. They waited 685 minutes in
  all, 39 minutes at the median (MEASURED). Nine of them were small. This change overlaps with change 2 on those nine.
- Risk: a larger landing. A red is harder to trace to one commit, and a replay onto origin/main conflicts more often.
- The check that stops a bad landing: the door itself. Its checks do not change.

## The six measurements

### Measurement 1: each publish, its wait for a tree-check slot and its minutes inside the slot

The door keeps no timing record of its own. These rows come from what the door printed into agent transcripts, the
background-task outputs and the `waitalive` job outputs. Times are PST, the start of the publish call.
"Wait" is the door's own `took a tree-check slot after N s` line (MEASURED). A `>=` is the last `waiting N s` line
of a publish with no `took` line (lower bound). "In slot" is the sum of the `tree checks: ... in X s` and
`pipeline checks: ... in X s` lines (MEASURED). It does not hold the checkout, the replay or the push.

| start | run | wait min | in-slot check min | tree checks | pipeline checks (kept of import-named) |
|---|---|---|---|---|---|
| 13:19 | land-account-refire-fix | 37 | 23.4 | 26 | 116 of 315 |
| 13:36 | land-five-outside-review | 49 | 2.8 | 16 | 2 of 2 |
| 14:03 | file-new-machinery-review | 30 | 7.1 | 15 | 3 of 3 |
| 14:29 | land-account-refire-fix | 32 | 49.1 | 26 | 247 of 317 |
| 14:34 | restart-quiet-file-scan | 82 | 21.7 | 25 | 229 of 314 |
| 14:59 | calibrate-blind-round | 33 | 31.3 | 26 | 239 of 315 |
| 15:00 | calibrate-blind-round | 66 | 3.2 | 17 | 11 of 11 |
| 15:04 | land-five-outside-review | 68 | 18.4 | 26 | 216 of 315 |
| 15:17 | land-ignition-start-fixes | >= 50 | no result line in the record | | |
| 15:52 | run-unrun-live-checks | >= 50 | no result line in the record | | |
| 16:07 | land-ignition-start-fixes | 64 | 23.3 | 26 | 213 of 315 |
| 16:35 | land-five-outside-review | 80 | 2.1 | 26 | 2 of 2 |
| 16:36 | enlarge-brathek-north | 81 | 1.8 | 17 | 2 of 2 |
| 16:42 | run-unrun-live-checks | 55 | 28.8 | 25 | 220 of 316 |
| 17:50 | grow-stevedesktop-work-disk | 30 | 2.0 (no pipeline result line) | 26 | 210 of 318 |
| 17:56 | land-control-snapshot | 39 | 27.1 | 26 | 247 of 316 |
| 18:00 | land-five-outside-review | 52 | 2.6 | 26 | 2 of 2 |
| 18:05 | calibrate-blind-round | 57 | 3.1 | 19 | 10 of 10 |
| 18:21 | run-unrun-live-checks | 45 | 4.3 | 15 | 2 of 2 |
| 18:28 | fix-door-starved-by-load-line | 41 | 33.4 | 25 | 229 of 316 |
| 18:49 | grow-stevedesktop-work-disk | 41 | 20.2 | 26 | 226 of 318 |
| 18:59 | land-five-outside-review | 50 | 1.8 | 26 | 2 of 2 |
| 19:14 | run-unrun-live-checks | 37 | 24.6 | 25 | 190 of 316 |
| 19:16 | calibrate-blind-round | 35 | 24.8 | 25 | 195 of 316 |
| 19:26 | fix-ignition-blind-look-stop | 51 | 30.9 | 26 | 195 of 316 |
| 19:52 | Conductor (bench seat) | 47 | 3.4 | 9 | 1 |
| 19:53 | land-five-outside-review | 38 | 4.6 | 26 | 2 of 2 |
| 20:25 | calibrate-blind-round | 27 | 22.0 | 25 | 190 of 318 |
| 20:39 | land-five-outside-review | 25 | 1.7 | 19 | 2 of 2 |
| 20:46 | fix-stage-three-exit-passes | 19 | 26.7 | 26 | 219 of 319 |
| 21:06 | grow-stevedesktop-work-disk | 13 | 2.0 | 17 | 7 of 7 |
| 21:07 | fix-gemini-worker-picks-tickets | 15 | 1.5 (no pipeline result line) | 26 | 228 of 318 |
| 21:12 | land-five-outside-review | 20 | 2.6 (no pipeline result line) | 26 | 237 of 317 |
| 21:17 | Conductor window | 25 | no result line in the record | | |

Sums (MEASURED): 32 `took` waits, 1,383 minutes in all, 40 minutes median, 82 minutes most. Seven more waits have
only a lower bound (5 to 60 minutes). 15 wide publishes with 100 or more pipeline tests had 406 minutes of check time
(median 24.8). 16 wide publishes with fewer had 47 minutes (median 2.6).

Holders: the waiting lines name the slot holders by pid. Within one waiter's own lines, a pid seen from wait `a` to
wait `b` held the slot at least `b - a`. 70 holder pids were seen from 1:19 PM to 9:40 PM, 924 minutes in all, the
longest 54 minutes (MEASURED, lower bound). The table above has 39 wide publishes, so about half of the holders are
publishes that no transcript or `waitalive` job of the window shows.

### Measurement 2: the count of checks selected, and why

- Tree checks (the 32 whole-tree checks): 59 runs, median 17 checks and 71 seconds a run, 102 minutes in all
  (MEASURED). The door prints no reason for each tree check. The reason per check is UNMEASURED.
- Pipeline tests: 31 runs, 3,805 checks, 445 minutes in all (MEASURED).
- Import closure (MEASURED, by a read-only replay of `publish.door_inputs` on HEAD `3ab7ebcb0e68`): the median test's
  closure is 509 files. 508 files are each in the closure of 300 or more of the 342 tests. So a change to almost any
  pipeline `.py` file names about 315 tests. Of 32 selection lines in the window, 20 named 300 or more.
- Read records (the door's `N of the M tests ... read a changed path or have no record that decides` line, MEASURED):
  a wide publish kept a median 195 of 315 and left out about 100. No publish printed "the read records were not
  used".
- Why each kept test was kept (ESTIMATE, by a replay of `door_reads.relation` for the named paths of 13 wide publishes
  against today's records and origin/main):

| reason | tests of a wide publish |
|---|---|
| the record ran another version of a file it read (stale) | 140 to 146 |
| the record holds a read the hook cannot see | 34 |
| it read a changed path (input changed) | 5 to 68, about 14 at the median |
| no record of a green run | 0 |
| left out: it read none of the changed paths | 70 to 135 |

  The replay uses the paths named on the command line. The door also counts the run's other local commits. So the
  replay is a floor on "input changed".

### Measurement 3: minutes that single checks waited for a check slot inside a held slot

- The check-slot gate prints a waiting line at most once per 30 seconds for each publish, and no line when a check
  takes its slot. So the minutes are counted as lines times 30 seconds: the minutes with at least one check of the
  publish waiting.
- The 15 wide publishes with 100 or more pipeline tests: about 390 of their 406 in-slot minutes had a check waiting
  (ESTIMATE). 243 of those minutes were under the load line. The longest single wait seen was 717 seconds (MEASURED,
  lower bound).
- So a wide publish ran its checks about one at a time. Its selected tests take about 1,480 seconds when run alone
  (ESTIMATE, from the `seconds` of each row in `pipeline_tests.d`), and the median wall time of their pipeline checks was about 1,420 seconds.

### Measurement 4: the ten checks with the most total minutes

The door prints no time for a single check. So: the green runs kept in the read store in the window (`door-reads`, one
record per distinct set of `.py` versions, at most 16 a test: a floor on the runs), times each test's `seconds` row
(one run alone, measured 2026-11-15). ESTIMATE. Many `seconds` rows read exactly 60, a round number. Treat those as
unmeasured until a run confirms them.

| test | records in window (floor) | seconds alone | minutes |
|---|---|---|---|
| `src/RimMandrake/rimflow/selftest_maturation_dispatch.py` | 16 | 73.3 | 19.5 |
| `src/RimMandrake/rimflow/selftest_conductor_authority.py` | 16 | 64 | 17.1 |
| `src/RimMandrake/rimflow/selftest_whole_jobs.py` | 16 | 60 | 16.0 |
| `src/RimMandrake/rimflow/selftest_control_settings.py` | 16 | 60 | 16.0 |
| `src/RimMandrake/rimflow/selftest_codex_host.py` | 16 | 60 | 16.0 |
| `src/RimMandrake/Utils/selftest_account_plan_sweep.py` | 16 | 60 | 16.0 |
| `src/RimMandrake/rimflow/selftest_gemini_lane.py` | 15 | 60 | 15.0 |
| `src/RimMandrake/rimflow/selftest_game_lock.py` | 15 | 60 | 15.0 |
| `src/RimMandrake/rimflow/selftest_conductor_jobs.py` | 13 | 60 | 13.0 |
| `src/RimMandrake/rimflow/selftest_control.py` | 16 | 40 | 10.7 |

The store kept 4,021 records in the window, for 300 tests. The 315 tests in the large closure take 2,118 seconds
alone in all, 2.0 seconds at the median. The time is spread wide: no one test dominates. The count of tests is what
costs.

### Measurement 5: publishes a helper run makes, and how many took a tree-check slot

75 publishes printed door lines in the window. 39 took or waited for a tree-check slot, 22 used the independent lane,
and 14 printed neither (MEASURED). Ledger-only landings (`rimflow ... --publish`) do not reach the door, so they are
not counted.

| run | door publishes | took or waited for a tree-check slot |
|---|---|---|
| Conductor's bench seat | 11 | 4 |
| land-five-outside-review-branches | 9 | 8 |
| run-unrun-live-checks-of-bridge-review | 8 | 4 |
| Operations | 6 | 1 |
| calibrate-blind-round-and-live | 6 | 5 |
| enlarge-brathek-north | 4 | 1 |
| grow-stevedesktop-work-disk-pool | 4 | 3 |
| build-ignition-first-version | 3 | 0 |
| six runs | 2 each | 1 or 2 each |
| twelve runs | 1 each | 4 in all |

Of the 32 measured waits, 16 were a run's second or later wide publish (685 minutes, MEASURED).

### Measurement 6: the slots of commit `73d4b5b43cb9` under the load of this evening

- The tree-check slots stay at 2 (`SLOTS`). The fix does not change them.
- The fix sizes the check line over the load line: the smaller of `int((idle - 0.45) x 14)` and
  `int(GiB available - 4)`, at least 1.
- 117 distinct waiting lines from the new code, 8:08 PM to 9:40 PM (MEASURED):

| allowed checks at once | lines |
|---|---|
| 1 | 103 |
| 2 | 10 |
| 3 | 2 |
| 4 | 2 |

- Processor idle: 1% to 79%, 30% at the median. Memory available: 14.7 to 18.3 GiB, never the limit. 1-minute load:
  9.5 to 27.3, 18.4 at the median. Idle was the limit in all 117 lines. No line was at the alarm line.
- So tonight the fix allowed one check at a time almost always. The machine had no idle processors to give. The fix
  helps when the load average is high and the processors are idle (the case of 3:21 PM). That was not the case
  tonight.

## Seen, not measured

- The door keeps no timing record of its own. Every number here was read from agent transcripts and `waitalive`
  outputs. A publish from a timer or from a run with no transcript is not seen. About half of the slot holders are
  such publishes.
- The check-slot gate prints no line when a check takes its slot. So the wait of a single check is only a lower bound.
- The static import reader ties almost every pipeline test to almost every pipeline file (median closure 509 files).
  The import selection decides almost nothing. The read records do all the narrowing.
- The tree-check slot reads no load. The checks inside it do. A holder at one check at a time keeps the slot for 25
  to 50 minutes while other publishes wait.
- A few `waitalive` publish jobs show 27 to 37 minutes from start to end beyond their wait, with under 3 minutes of
  checks. The `out` file of a `waitalive` job name is appended to, so one file can hold several attempts. The cause
  of those minutes is not known.

## How this was measured

- Scratch: `/mnt/d/ClaudeWork/scratch/publish-wait-2026-12-02/` (`bin/` the scripts, `data/` the one read of the
  records and the parsed rows).
- Sources, read once: 311 Claude transcripts of the window, their saved large outputs and background-task outputs
  (`harvest.py`), and 44 `waitalive` jobs with door lines (`harvest_wa.py`).
- Probe: the harvest found the 12 `tree-check slot` lines of a 9.8 MB transcript that `grep` found, and this run's
  own claim publish.
- A first replay that modelled the queue with only the publishes seen gave 78 minutes of wait against 1,383 measured.
  It missed the unseen holders, so no number on this page comes from it.
