# What the publish checks cost and what they caught (2026-12-04, 6:30 AM PST)

Written by the Conductor on the owner's order of 6:22 AM PST 2026-12-04: "start a full review of the publish process.
This testing is utterly out of control. You had a bunch of reviews going on what's wrong with publishing yesterday. I
never saw a review on that. Which tests even mattered, that sort of thing. I want a markdown on that analysis right
now." And at 6:28 AM: "I'm starting to think I need to put a time budget on your testing and force you to comply with
it, so you have to give up one test if you want to keep another..."

Every number below is MEASURED from Archmagi's own record of its publish door
(`D:\ClaudeWork\logs\rimmandrake\publish_door.jsonl`), unless the line says otherwise. The record holds 894 publishes
in 32 hours: 2026-12-02 10:16 PM PST to 2026-12-04 6:17 AM PST. SteveDesktop keeps its own record; it is not in these
numbers.

## The answer in six lines

1. **The checks stopped almost nothing.** Of 894 publishes, at most 12 were refused because a check was red (1.3%).
2. **Most checks have never failed.** 309 of the 385 checks never went red once. They ran 17,534 times and used 54 hours
   of processor time, half of all check time.
3. **Most red readings were noise.** 777 check runs were red. 582 of them were inside publishes that landed anyway: a
   check that is red all the time, or red by chance. Five checks made 572 of the 777.
4. **The price.** 107 hours of check time in 32 hours of clock. Checks then waited another 171 hours in total for a
   free processor slot. The publishes themselves took 85 hours of the agents' wall time.
5. **Yesterday's work helped, and it is not enough.** The median large publish went from 184 tests and 27 minutes
   (Dec 3) to 54 tests and 10 minutes (today). The longest publish today still took 33 minutes, and the longest wait
   for a slot was 28 minutes.
6. **Your time budget is the right fix.** It is how large software teams solve this. My recommendation is below.

## 1. What the door did in 32 hours

| | count |
|---|---:|
| publishes | 894 |
| landed | 839 |
| refused | 40 |
| ended in an error of the door itself | 15 |

Why the 40 were refused:

| reason | count |
|---|---:|
| a pipeline test was red | 9 |
| a whole-tree check was red | 3 |
| nothing to publish (the work was already on main) | 4 |
| the mod's C# build failed | 2 |
| a mechanical fault of the door (a `git add` on a path that is not there, a held file) | 4 |
| other reasons, not classed here | 18 |

So a test was the reason for at most 12 refusals. Whether each of the 12 was a real fault, a chance red or a check that
was already red is UNMEASURED: it needs a read of those 12 records. I have not done that read.

## 2. Which checks ever mattered

385 different checks ran, 25,518 times. A check "mattered" in the weakest sense if it was ever red.

- **309 checks: never red.** 17,534 runs, 53.9 hours.
- **76 checks: red at least once.** 777 red runs.

The checks with the most red runs:

| check | red runs | of runs | what the pattern says |
|---|---:|---:|---|
| `selftest_time_budget_lint.py` | 208 | 317 | red two times in three: a standing red, not a catch |
| `time_budget_lint.py` | 127 | 184 | the same standing red |
| `selftest_conductor_authority.py` | 93 | 221 | red 42% of the time: standing or chance |
| `could_not_look_lint.py` | 83 | 136 | red 61% of the time: standing |
| `selftest_art_passes_game_pause.py` | 61 | 133 | red 46% of the time: standing or chance |
| `selftest_publish_one_setting_selects_few.py` | 33 | 71 | a test of the door itself |
| `selftest_treecheck_slots.py` | 23 | 142 | a test of the door itself; known to read red by chance under load |
| `selftest_no_bare_cuts.py` | 20 | 175 | |
| `failure_counter_lint.py` and its selftest | 29 | 250 | |
| the other 66 checks together | about 100 | | one to nine red runs each |

The first five rows are 572 of the 777 red runs. A check that is red half the time cannot tell a good change from a bad
one. The door already lets a publish through a check that is red on main, so these checks cost time and decide nothing.
The irony of the first row: the check that is red most often is the lint for time budgets of tests.

The checks that most plausibly caught a real fault are the 66 with a few red runs each. Together they are about 100 red
runs in 25,518.

## 3. Where the time went

The twelve most expensive checks used 46 of the 107 hours:

| check | runs | seconds each | hours |
|---|---:|---:|---:|
| `selftest_list_dispatch.py` | 115 | 204 | 6.5 |
| `selftest_maturation_dispatch.py` | 131 | 175 | 6.4 |
| `selftest_control_settings.py` | 130 | 142 | 5.1 |
| `selftest_treecheck_slots.py` | 142 | 112 | 4.4 |
| `selftest_publish_delta.py` | 127 | 118 | 4.2 |
| `scene_library_mutants.py` | 103 | 136 | 3.9 |
| `selftest_maturation_autonomy.py` | 99 | 134 | 3.7 |
| `selftest_door_reads.py` | 80 | 138 | 3.1 |
| `selftest_conductor_authority.py` | 221 | 46 | 2.8 |
| `selftest_one_live_run_per_mod.py` | 123 | 76 | 2.6 |
| `selftest_control.py` | 142 | 64 | 2.5 |
| `selftest_ask_lane.py` | 86 | 83 | 2.0 |

Three things to see in this table:

- Four of the twelve are tests of the publish door itself. The door spends a large share of its time checking the door.
- Most of these seconds are from before last night's speed work. The diet page measures the first three at 12, 27 and
  30 seconds each now. So the table overstates today's cost of those rows.
- These are per-run seconds on a loaded machine. The same tests run alone are several times faster.

By kind of publish, today since 4:30 AM PST (81 publishes):

| kind | count | median total | worst total | median wait | worst wait | tests selected, median |
|---|---:|---:|---:|---:|---:|---:|
| no pipeline test (text, ledger, art) | 49 | 21 s | 49 s | 0 | 0 | 0 |
| a few tests | 6 | 208 s | 496 s | 0 | 0 | 14 |
| many tests ("wide") | 26 | 616 s | 2,008 s | 94 s | 1,683 s | 54 |

The same row for wide publishes on 2026-12-03: 104 publishes, median 1,633 s, worst 7,958 s, 184 tests selected.

This morning's stall, which you saw: six publishes queued behind two slots, and my own three text commits waited
12 minutes. The record above says a text publish takes 21 seconds, so that wait came from the queue, not from tests of
my change. Why a text publish queued behind code publishes is UNMEASURED; I pushed past the door on your order before I
read it.

## 4. What yesterday's reviews produced, which you did not see

Yesterday there were three pieces of work. None was brought to you as one page. That is my predecessor window's
failure and mine.

- **The three-plan design** (`design/specs/2026-12-03-publish-gate-cost/`, pages `00-problem.md` to `03-merged.md`).
  A design by the Conductor at high effort, a blind second design by GPT, and GPT's critique. The three plans:
  more capacity at the door; make the door do less; verify less often than you land (a "train"). You ruled at
  5:52 PM PST: "Use the cheap approach for now, immediately. No publish train." Its closing page (`04-outcome.md`) was
  never written.
- **The capacity change** (`trial_two_slots.md`): SteveDesktop went from one large-publish slot to two. Before it,
  the median wait for a slot there was 85 minutes.
- **The test diet** (`05-test-diet.md`): a replay of 35 real publishes. It cut the median large publish from 73 to 51
  tests and from 1,927 to about 373 test-seconds (an estimate by replay, not a measurement at the door). It deleted no
  test: it found that most selections came from tests reading things that no case needed, and most seconds from tests
  reading the live ledger.
- **A second analysis by Codex** exists (`design/specs/2026-12-03-publish-checks-rethink/`, an analysis and a
  skeptical review, 65,000 characters together). I have not read it in this window, so nothing here rests on it.

What none of yesterday's work asked is your question: which tests have ever earned their place. Sections 1 and 2 are
the first answer.

## 5. Your time budget: my view

It is a good idea, and it is the standard one. Teams with this problem split checking in two. A short fixed set runs
before a change lands. Everything else runs after it lands, on the tip, and a failure there raises an alarm and a
revert. The evidence for it here is strong: half of all check time went to checks that have never failed, and the
checks that fail most are noise.

What I would build, in order:

1. **A fixed budget at the door.** A publish gets a fixed amount of check time. I propose 120 seconds of wall time on a
   machine at normal load. A test holds a place inside the budget only by its record: real catches for each second it
   costs. To add a test, another one leaves. Text, ledger and art publishes run no test, as today.
2. **No queue.** A publish never waits for a slot. If the door cannot check it inside the budget now, it lands, and the
   tip check reads it.
3. **Everything else runs on the tip, after landing.** The tip verifier already exists and runs on a timer. A red there
   opens one fix ticket and offers a revert. Long tests and the mutation suites run nightly only.
4. **Runs start from the last verified version of main, not from the newest.** This removes the one real danger of
   landing first: a broken launcher or spend tool on main for a few minutes. Launchers and timers would read a pointer
   to the last commit that the tip check passed.
5. **A check that is red on main does not run at the door at all.** Fix the five noisy checks today or switch them off
   at the door today. This alone removes three red runs in four.

What it costs: a bad pipeline change can sit on main until the tip check reads it. Step 4 keeps running agents off that
version. A revert is one ordinary commit.

## 6. Decisions that are yours

- **The budget number.** I propose 120 seconds. A smaller number forces harder choices sooner.
- **Land first for pipeline code too**, with step 4 as the guard, or keep a small pre-landing set for the files that
  launch runs and count spend. Yesterday you chose the cheap approach for every file; this goes one step further.

## What this page does not have

- SteveDesktop's record. Its door has one or two slots and was the worse stall yesterday.
- A read of the 12 test refusals, to say which were real faults.
- A measurement of how often a fault reached main and was caught later. That is the number that says what the door
  misses, and nobody has taken it.
- The Codex analysis of yesterday, unread.
