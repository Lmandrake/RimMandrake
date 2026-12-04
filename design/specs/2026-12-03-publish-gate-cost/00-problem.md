# The publish gate costs too much: the problem and the measurements (2026-12-03)

Item `RIMMANDRAKE_CUT_PUBLISH_GATE_COST_NOW_THREE_PLANS_CODEX_REVIEW`. This page states the problem and what was
measured. It proposes nothing.

## The owner's words (2026-12-03, about 5:16 PM PST)

"ENOUGH. I am tired of you complaining about "The Slow Publish Door." We're fixing this RIGHT NOW. I want a Fable 5.2
High-caliber three-possibility plan on how we can reduce the cost of this publish gate right away. This is absurd. How
do other people avoid this? Do a GREAT job on this answer. Then send your proposals to CODEX for deep analysis and
enrichment and skeptical review. Then present them to me here coherently."

And at about 5:35 PM PST, quoting the Conductor's report of a stalled queue: "This must never keep happening again".
The report that he quoted: six publishes waited at one machine's gate, three agent runs sat idle behind the gate for 45
to 50 minutes, the repair of the slow gate was itself one of the six, and the Conductor only said that it would look
again later.

## The system

- One private Git repository. One branch, `main`, on one remote. Nobody uses pull requests or a hosted CI service.
- The writers are AI agent runs (Claude, Codex), 10 to 20 at one time, on two Linux (WSL2) machines: Archmagi (14
  cores) and SteveDesktop (18 cores). The same machines also run the agents themselves and two game instances each.
  Each run works in its own clone. A run's context ends when the run ends: the author of a change is gone afterwards.
- A run lands work with `./publish`. The publish gate ("the door") is local code in the clone
  (`src/RimMandrake/Utils/publish.py`, about 2,900 lines). It replays the run's commits onto current `origin/main` in a
  kept check tree, runs checks there, and pushes. A publish from machine A does not know about machine B's queue.
- The repo holds a game mod project and the "pipeline machinery": about 350 Python tools, hooks and their selftests
  that launch, gate, account for and judge the agent runs. A broken pipeline tool on `main` can void runs or spend
  tokens wrongly, because launchers, timers and every new run read `main`.
- Checks at the door are of two kinds:
  - 32 "whole-tree checks" (lints and census checks), selected by declared inputs. Mean 6 to 11 seconds each.
  - About 340 "pipeline tests" (Python selftests of the pipeline machinery), mean 17 seconds (Archmagi) to 29 seconds
    (SteveDesktop); 16 of them take over 60 seconds on Archmagi and hold 49 percent of one full pass (1,901 of 3,874
    seconds). One full pass of all pipeline tests is 65 processor-minutes on Archmagi and 128 on SteveDesktop.
- Selection of pipeline tests uses a "read record": a hook records every file that a test read on its last green run,
  with the version of each file. At the door a test is selected when:
  - **touched**: the publish changed a file that the record says the test read (or the test's own file or imports);
  - **stale**: the record "ran another version" of some file, because an EARLIER landing by someone else changed that
    file and no fresh record was made since;
  - **blind**: the record holds a read that the hook cannot see (a Git child, a shell child, a systemd call);
  - no record exists.
- Lanes: a publish with no pipeline test takes no slot ("none"). A publish with few pipeline tests uses an
  "independent" check tree. A publish with many pipeline tests is "wide" and must hold one of the machine's wide
  slots: 2 on Archmagi, 1 on SteveDesktop (the owner chose one check tree there on 2026-11-29 because that machine's
  work disk is 80 GB; 25 GB are free today, one more tree is about 2.7 GB). Waiters are served first come, first
  served. The door has no priority option.
- Each single check also needs one of the machine's per-check slots (half the cores). While the machine's load average
  is at or over 1.25 per core, a check takes no free check slot and waits.
- A background refresher (`door_reads_refresh.py`, a 5-minute timer per machine) can run stale tests at the tip of
  `main` and write fresh records. Today on Archmagi the refresher stopped at once on most runs, because the machine's
  load was over the line ("STOPPED: the load is at or over its line").
- Rules that bind any design here:
  - A test is as strict as the harm it guards, and no stricter. Spend testing where the evidence is likely to change
    what we do, weighed against its cost.
  - After a change, only the checks that the change touches run again. When the relation cannot be read for a check,
    that check runs again.
  - No `push --force` and no rewritten history. A revert is an ordinary new commit.
  - A limit names the danger that it guards, or the limit goes.
  - A whole-tree check that is already red on `main` rings an alarm; the door then refuses only a change that touches
    the cause or adds a failure.

## What the door's own timing record says

The record is one JSON line per publish, written by the door on each machine. Window: 2026-12-02 10:16 PM PST to
2026-12-03 5:03 PM PST, about 19 hours. Computed on 2026-12-03 at 5:25 PM PST with
`design/specs/2026-12-03-publish-gate-cost/evidence/door_stats.py` and `door_stats2.py`. All figures are MEASURED from
those records unless marked.

| | Archmagi | SteveDesktop | both |
|---|---:|---:|---:|
| publishes | 632 | 359 | 991 |
| publish wall time, hours | 62.4 | 88.6 | 151.0 |
| wide publishes | 70 | 65 | 135 |
| wall time of the wide publishes, hours | 47.9 | 82.1 | 130.0 |
| of that, waiting for a wide slot, hours | 16.7 | 62.1 | 78.8 |
| wide publish wall, median / 90th percentile, minutes | 38 / 73 | 83 / 116 | |
| pipeline tests selected per wide publish, median | 214 | 211 | |
| wide publishes that ended without a landing | 20 | 12 | 32 |
| wall time of those, hours | 11.5 | 14.2 | 25.7 |
| summed waits of single checks for a per-check slot, hours | 129.7 | 0.2 | |

- So 13.6 percent of the publishes (the wide ones) cost 86 percent of the publish wall time.
- A publish with no check costs 19 to 25 seconds (median). A publish in the independent lane costs 55 to 130 seconds.
- Why each executed pipeline test was selected, by processor time of the test runs (both machines):

| why selected | test runs | hours | runs with a non-zero exit |
|---|---:|---:|---:|
| touched (the publish changed something that the test read) | 2,963 | 8.9 | 41 |
| stale (an earlier landing changed a file; the record is old) | 15,077 | 98.9 | 531 |
| blind (the hook cannot see a read) | 2,929 | 19.7 | 33 |
| no record, other | 126 | 0.2 | 1 |

- So 93 percent of the pipeline test time at the door (118.6 of 127.7 hours) went to tests that the publish's own
  change did not select.
- 15 hot files cause 75 percent of the stale selections. The first five: `rimflow/control.py` (21 percent),
  `rimflow/detached_helper.py` (12), `Utils/maturation_now.py` (9), `rimflow/brief_text.py` (5),
  `Utils/account_plan.py` (4). Many landings change these files, and most tests read them.
- The non-zero exits are mostly the same few checks, again and again, on both machines over 15 hours:
  `selftest_time_budget_lint.py` (253 runs with exit 1), `time_budget_lint.py` (166), `selftest_conductor_authority.py`
  (144), `could_not_look_lint.py` (99), `selftest_art_passes_game_pause.py` (91). ESTIMATE (about 90 percent): these
  are reds that already stand on `main`, read again by every publish on its candidate and on its base.
- The door refused 18 publishes for a red check in the window. In at least 12 of the 18, the red list holds the
  standing reds named above.
- 52 runs made the 135 wide publishes. 16 runs made 88 of them (three or more wide publishes each): a run publishes,
  the door names a fault of form or a reviewer changes something, and the run publishes again at full price.
- Queue arithmetic for the wide lane (from the table): SteveDesktop serves one wide publish in about 18.5 minutes of
  work and got 3.4 wide publishes an hour with one slot: about 105 percent of its capacity. Archmagi serves one in about
  27 minutes with two slots and got 3.7 an hour: about 84 percent. On Archmagi a wide publish ran its about 250 checks
  with an effective parallelism near 1, because single checks waited for per-check slots while the load was over the
  line.

## What is already in flight

- A repair is coded by Codex and waits in SteveDesktop's own door queue since 3:39 PM PST (item
  `RIMMANDRAKE_CHARGE_PUBLISH_ONLY_ITS_OWN_CHANGE_STALE_RECORDS_REFRESH_AT_TIP`): at the door a stale test is selected
  only when the read set of its stale record meets the publish's own changed paths (or its own file or imports
  changed); one background job at the tip runs each stale test once and rings an alarm on a red; one setting restores
  today's behaviour. Accepted loss, as written on the item: a break through a file that the stale record does not name
  reaches `main` and is found at the tip, not before the landing.
- An analysis and a skeptical review of the publish checks were written this morning
  (`design/specs/2026-12-03-publish-checks-rethink/`). They recommended small consolidations first and rejected or
  deferred: landing first with a later check (example: commit `19836b38c778` put a half-finished settings migration on
  `main` for 8 minutes 39 seconds, and a restore run can change state that a revert cannot undo), a batch queue
  (pair-induced reds, a broken prefix hidden by the batch tip, commit identity), and a last-known-green pointer (a
  consumer can read green code with newer settings or ledger). Those pages did not have the selection-reason hours or
  the queue arithmetic above.

## The stall that he quoted was not bound by the processors

MEASURED on SteveDesktop at 5:11 PM and 5:23 PM PST 2026-12-03: six to seven publishes waited for the one wide slot
(the oldest for over 90 minutes) while the load average was 8.0 and then 2.8 on 18 cores, with 55 GB of memory
available. The machine was mostly idle. The wait was for the slot count, not for processor time. SteveDesktop has no
record refresher installed (`rm-door-reads-refresh.service` is not found there), so its records go fresh only when a
publish itself runs the tests. On Archmagi the refresher ran to its end once in the last three hours (177 tests in
1,919 seconds, 135 records made fresh at 4:56 PM); twelve minutes later, at the next tip, 207 of 365 records were
stale again, because a hot file had landed.
