# CENSUS: limits that end work, against ten times their longest measured run (2026-12-07)

Line `RIMMANDRAKE_HOLD_EVERY_WORK_ENDING_LIMIT_TO_TEN_TIMES_ITS_LONGEST_RUN`. The user's words, 2026-12-07 10:35 AM PST:
"3600 second cut-off falls under the 'what is this guard protecting' rule, right? I wonder why it didn't get re-examined?
Please scan for more of these that should fall under the x10 rule".

Readings are marked **measured** (read or run in this run) or **read** (read from code). "14 days" is 2026-11-23 to 2026-12-07.
The user journal and the unit logs are Archmagi's (`journalctl --user`, 112,727 `Consumed` lines); the Gemini job results are
`/mnt/d/ClaudeWork/rimmandrake/dispatcher/list_dispatch/codex_lane/jobs/*/result.json` on Archmagi.

## 1. The answer: which line, what danger, why nothing asked

**The line (measured).** 7 Gemini whole jobs ended `void` with `Command '[.../agy', '--print', ...]' timed out after 3600
seconds` (job results, 2026-12-06 9:38 PM to 2026-12-07 9:57 AM; among them the FlowWorks proof rebuild at 7:07 AM). The cut was
`subprocess.run(argv, timeout=codex_lane.GIT_TIMEOUT_S)` in `gemini_lane.run`. `codex_lane.py:140` read
`GIT_TIMEOUT_S = 3600  # budget: class=call`: a limit written for a git call, borrowed by name for an `agy` session. The
session had no wall limit of its own to name (a Claude run has none; the worker's own hang guard is 24 h).
It was repaired at 10:07 AM (`51df246187`: `gemini_lane.RUN_HANG_S` = 24 h); nothing was cut after 9:57 AM.

**The danger written beside it.** `class=call` stands for: "a hung local command (git, systemctl, one small tool) holds its caller
with no end", longest run 4 s (`time_budget.CLASSES["call"]`). No danger of an agent session was ever written beside the 3,600:
the label belonged to a git call, and the session took its number without its label.

**Why no check questioned it.** Three reasons, all measured by reading the checks:

1. `time_budget_lint.py` read the label and nothing else. A `class=` tag gave the number the class's longest run (4 s), and the
   one test was "number at least 10 times 4 s", so any number above 40 s passed: 3600 was 900 times the longest run and 2 times
   the class's own number (1800 s). **No test asked whether a number was above its class's number.** Repaired here
   (`t_a_class_tag_carries_the_class_number_at_most`): such a tag is RED, and it names the class, its number and its longest run.
   Three more tags stood above their class's number and are repaired (section 4).
2. The lint reads the number where it is defined. A use `timeout=other_module.NAME` is not a number of its own, so the borrow
   in `gemini_lane.run` was never seen. This stays a gap: it is written in `design/specs/2026-11-24-time-budgets/boundary.md`
   (DOES NOT SURVIVE, `a-constant-borrowed-for-another-kind-of-call`). The class-number test shrinks it: a constant that bounds a
   git call can no longer sit at a session's size.
3. `call_deadline_lint.py` asks only that a `timeout=` is present; it never reads the value (read). The nightly review of limits
   did not look at it either: the 2026-11-24 census had set the class from a sample of 225 git calls, and nobody had run that
   class against a call that is not a git call.

**The same hole cut three more kinds of work, found by this scan (measured, section 3):** a `systemd-run` argument string
(`RuntimeMaxSec=3600`) was a known gap of the lint's own page (`a-budget-in-a-string`, 2026-11-24), never closed, and it ended 3
working clone returns. That is the finding: the gap was written down and then left as a gap, with no ticket.

## 2. What was counted

`python3 src/RimMandrake/Utils/time_budget_lint.py --list` finds 878 time budgets in pipeline machinery (measured, 2026-12-07,
before this run's edits): 258 stand in tests; 622 stand in code, units and lists. Of those 622: 260 carry a class or a record, 92
say "never reached in the 14 days", 31 say "its reach leaves no record", 114 say "ends no work", 125 stand in
`time_budgets.json` from before the lint (each with a `longest_s`). Every one of the 387 that carry a longest run was divided
by it (measured): only the 10 in section 5 are under 10 times; the rest are at 10 times or more.

A ratio is only as good as the run that it divides. So the scan went past the ratio:

- the journal of 14 days, for each limit that ended a unit (`Failed with result 'timeout'`, `State 'stop-post' timed out`,
  `start operation timed out`, `timed out after`), section 3;
- the 125 baseline entries, for a record that measured another thing than the call bounds (section 4);
- the strings of `systemd-run` argument lists, which the lint did not read.

**Not counted (stated, not hidden):** size and count caps, tries and leases are not time budgets, and no "longest measured run"
applies to them. Section 6 lists the ones on the agent-job path. A limit that is not a number in a file the lint reads (a
`timeout` inside a shell one-liner in a brief, the Claude Code Bash timeout) is not in this page: UNMEASURED.

## 3. Limits that fired in the 14 days

| limit | file and line | what it ended | danger written beside it | longest measured run of the thing | ratio | fired, and what was lost | state |
|---|---|---|---|---|---|---|---|
| agy session wall = `GIT_TIMEOUT_S` 3600 | `gemini_lane.py` (the call), `codex_lane.py:140` | a Gemini whole job | none for a session (a git call's label) | a Gemini job unit ran 33,341 s (9 h 16 min), 405 job units (journal) | 0.1 | 7 voids (7 whole Gemini jobs of up to 1 h each, 7 tries; the FlowWorks proof rebuild lost its stage) | repaired 12-07 10:07 (`51df246187`, 24 h); `GIT_TIMEOUT_S` now 1800 and is the class's own number |
| `RuntimeMaxSec=3600` of the clone return unit | `detached_helper.py:982` (`return_argv`), `control.py:3078` (`reap`) | a return that bundles a clone, lands and syncs | "only other bound" on a hung return; no longest run beside it | 1251 return units: 1174 s uncut; 3 cut at 3600 s while using 51 min to 2 h 50 min of CPU | at most 3.1 | 3 returns (2026-11-26 2:36 PM, 12-03 10:11 AM, 12-06 7:31 PM): the clone stayed unreturned; the record of `rm-clone-return.service` read "longest 289 s" from 2026-11-24 | **repaired**: `detached_helper.RETURN_MAX_S` = 12 h on both ways to start the unit (12 times 3,602 s); `RETURN_WAIT_S` follows it |
| default `TimeoutStopSec` 90 s on the job unit's `ExecStopPost=work-end` | `codex_lane.py:870` (`launch_work`) | the end step of a job (end packet, ledger write, publish) | none: systemd's default, no line in the file | detached stop steps that hold a publish: 584 s; work-end's own time: **UNMEASURED** (4 were cut at 90 s) | under 0.2 | 4 of 405 job units (2026-12-02 twice, 12-05, 12-06): `State 'stop-post' timed out`, `Failed with result 'timeout'` after jobs of 31 min to 8 h 24 min | **repaired**: `codex_lane.WORK_END_STOP_S` = 6000 s (10.3 times 584 s) |
| `systemctl --user start rm-dispatcher.service`, 60 s | `seat_restart.py:4439` | the wait of the restart window for one tick | none; baseline record "30 calls sampled", `longest_s` 0.014 | the whole oneshot tick, 111.5 s | 0.5 | 3 times `[now-run] tick failed: ... timed out after 60 seconds` (the tick itself ran on) | **repaired**: 1200 s with its own tag |
| `TimeoutStartSec=45 s` of `rm-control-snapshot.service` | unit file | one ssh push of the control store to SteveDesktop | the unit's tag now names it | longest ssh push 29.98 s; the code's own send deadline is 300 s | 1.5 | 23 (2 on 12-05, 21 on 12-06): "45 s here killed 18 sends in 6 h on 2026-12-06" | repaired before this run: 330 s |
| systemd's default start-pre 90 s on `rm-artpiped.service` | unit file | `./sync` at the daemon's start | the unit's comment names it | the fetch after 10 days: 243 s | 0.4 | 27 restarts on 12-04, 22 GB of temp packs | repaired on 12-04 (`TimeoutStartSec=infinity`, git guard 2700 s) |
| `STOP_S` = `TimeoutStopSec` 600 s of a detached run | `detached_helper.py:105` | the run's stop steps (finish, wrapup, return start) | "the stop steps hold a publish" | 584 s; two stop steps ran longer | 1.0 | 2 (`rm-detached-bench-...-mend-flowworks-liquid-rules`, 11-28, ran 3 h 55 min; `...-give-one-mod-a-digest-hook-s...`, 11-27): `State 'stop-post' timed out`; what the stop steps had left undone: **UNMEASURED** | **stays** (the user's stop; the page `design/specs/2026-11-24-time-budgets/boundary.md` LIMITS). Named for the Conductor: the fire is real, the user's reason for the number is not a measurement |

Units of other kinds with a `timeout` in the 14 days: `rm-running.service` and `rm-memwatch.service` on 11-24 (not
examined one by one: the journal shows no timeout of either unit after 11-24), and one `rm-harness-*.scope` on
12-01 (a helper run's scope; not examined, UNMEASURED).

## 4. Limits that stood on the record of a smaller thing (repaired here)

| limit | file and line | what its record measured | what it bounds | repair |
|---|---|---|---|---|
| `GIT_TIMEOUT_S` 3600 `class=call` | `codex_lane.py:140` | a git call, 4 s | git calls and one unit launch | 1800, the class's own number |
| `PREFLIGHT_MAX_S` 21600 `class=call` | `maturation_dispatch.py:3471` | a git call, 4 s | the whole preflight program (43 s to over 12 min, 2026-12-06) | tag of its own: longest 720 s; 21600 stays (30 times) |
| `timeout=6 * 3600` `class=judge` | `role_launch.py:2477` | a judge call, 5400 s class | the stage 5 judge step (longest 462 s) | tag of its own: longest 462 s; stays (46 times) |
| `TimeoutStartSec=11400` `class=launch` | `rm-crystallize.service:17` | a launch, 10800 s class | one filing and one launch (longest 896 s) | tag of its own: 12.7 times |
| `timeout=600` `class=rimflow` | `selftest_preflight_enforce.py:93` | a ledger call, 300 s class | a test's acceptance program | `class=call` (the program is a local command) |
| `timeout=600`, no tag | `handoff_record.py:589` | none (new budget, red on main before this run) | a `rimflow` write with `--publish`, which waits for the push lock (publish class, 584 s longest) | 21600 `class=publish` |
| `RuntimeMaxSec=10800` string | `left_open_continue.py:1239` | none (string, unread) | the continuation step (a launch, longest 896 s) | `class=launch` |
| `systemctl --user stop <run unit>`, 120 s | `maturation_dispatch.py:7754`, `infrastructure/stevedesktop/worker.py:2297` | a small call, 0.014 s | a stop that waits for the unit's stop steps (up to `STOP_S`, 584 s measured) | 6000 s with its own tag (10.3 times 584 s) |

## 5. Limits that stay under 10 times, each with its reason

| limit | file and line | ratio | reason it stays | fired in 14 days |
|---|---|---|---|---|
| `DOOR_BUDGET_S` 120 s | `test_budget.py:25` | 0.06 | the user's limit of 2026-12-04; past it, a check is deferred, never lost (ends no live work) | by design: each publish |
| `TIP_BUDGET_S` 600 s | `test_budget.py:27` | 0.4 | the Conductor's advice that the user heard, 2026-12-04; a check past it is deferred | by design |
| `NIGHTLY_BUDGET_S` 3600 s | `test_budget.py:29` | 0.9 | the user's limit of 2026-12-04 | by design |
| `STOP_S` 600 s | `detached_helper.py:105` | 1.0 | the user's stop (section 3) | 2 |
| `control.WRITE_NOW_DEADLINE_S` 6000 s | `control.py:143` | 10.0 | at the line | 0 read |
| `coverage_judge.TIMEOUT_S` 1500 s | `coverage_judge.py:89` | 3.2 | an edit of the calibrated brief costs a paid calibration (the brief's own words) | 0 in the journal and in the unit logs; the judge's own record is not read here: UNMEASURED |
| testq job deadlines 21600 s (4 sites) | `testq.py:2210`, `testq.py:2632`, `brake_release.py:176`, `visit_feed.py:471` | 5.3 to 8.5 | a worker at an older commit refuses a longer job before it syncs (boundary page, LIMITS) | 0 read |

The two that are named for the Conductor: `coverage_judge.TIMEOUT_S` (the cost of a calibration is a cost, and a judge cut at
1500 s on a run of 462 s would be a fault of the number; nothing shows a cut) and `STOP_S` (it fired twice).

## 6. Counts, tries, sizes, leases on the agent-job path (read, not time budgets)

| limit | file | what it ends | danger | note |
|---|---|---|---|---|
| `GEMINI_TRIES = 2` | `codex_lane.py:61` | Gemini tries per ticket, then the ticket goes to Opus | a ticket that Gemini cannot do must not hold the lane | counts failed tries whose check read fails on the published result; a void try, such as the 7 cut at 3600 s, is not a failed try (read: `gemini_failed`). No run length applies |
| `SLOT_SYNC_TRIES = 3` | `gemini_worker.py:232` | a slot's sync before the slot is left | a slot that cannot sync | retry count; no run length applies |
| `MAX_TRIES = 3`, `REFUSED_WAIT_S = 3600` | `stop_resume.py:56` | a resume refused 3 times is tried once an hour | a launch sent again on every pass (2026-11-20) | spacing, ends no work |
| `ARG_BRIEF_MAX = 100_000` | `detached_helper.py:120` | a brief over it rides in a file | the kernel's argument limit | a size; the whole stays in a file |
| `WHOLE_JOB_HANG_S` 60 h, `WHOLE_SESSION_HANG_S` 24 h | `job_clone_return.py:22`, `gemini_worker.py:242` | a hung whole job, a hung agy session | a silent job holds a slot and a clone | 2.6 times (24 h) and 6.5 times (60 h) the longest Gemini job unit (33,341 s). **Under 10 times the longest.** Not cut in 14 days. A whole agent job is to be guarded by spend and sign of life, not by a wall (brief, step 3): named for the Conductor, not removed here, because the sign-of-life read of an `agy` job does not exist (`any-provider` census: "Sign of life ... not read") |

## 7. Repairs of this run, with their tests

| repair | test (red before, green after) |
|---|---|
| a `class=` tag above its class's number is RED | `selftest_time_budget_lint.py` `t_a_class_tag_carries_the_class_number_at_most` |
| a `systemd-run` argument string `RuntimeMaxSec=N` (and `TimeoutStart/Stop/WatchdogSec`) is read as a budget | `t_a_systemd_run_property_is_a_budget` |
| a call that waits for a long unit is held to that unit | `t_a_call_that_waits_for_a_long_unit_is_held_to_that_unit_not_to_a_small_call` |
| the return unit's bound is `RETURN_MAX_S`, on both ways to start it | `selftest_detached_helper.py` `t_a_return_unit_is_not_ended_by_the_clock_while_it_works` |
| a job unit's end step has its own `TimeoutStopSec` | `selftest_codex_lane.py` `t_a_whole_job_unit_ends_its_end_step_without_systemds_default_cut` (watched red with the line removed) |
| the 8 repaired tags of section 4 | `time_budget_lint.py` reads GREEN on the tree (`t_the_tree`) |

## Untested

- The live behaviour of the new `TimeoutStopSec` on a real `rm-gemini-job-*` unit, and of `RETURN_MAX_S` on a real return: no
  unit was started (the brief says stop no live run; this run reads the argument lists in tests).
- The work-end duration after the repair: the cheapest measurement is the journal line `Consumed ... wall clock` of a job unit
  minus the main process's end, and it needs a job to end. Not taken here: UNMEASURED.
- The Work Desktop (SteveDesktop) readings: this run ran on SteveDesktop and read Archmagi's journal over ssh; the Work Desktop's
  own unit logs were not read.
