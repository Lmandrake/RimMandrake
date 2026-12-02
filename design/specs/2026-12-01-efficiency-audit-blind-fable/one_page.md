# Blind efficiency audit of the two pipelines: one page

**The wall:** I deleted the other report's folder from my clone before I read anything, dropped its two items from
every ledger read, and read no transcript, no Gemini scratch file and no Conductor log line after 4:00 PM PST. I saw
nothing of the report. Near it: your sentence in my brief ("1/3 of spend reduced, 600 fewer tickets"), and the Tweak
page `design/specs/2026-12-01-tweak-process/publish_door.md`, which Gemini wrote for another item and my brief told me
to read.

**Your words:** "We're not suffering from a lack of quality at the moment, it's efficiency that's killing us. How can
we get more efficient without entering the noise limit of ever-growing bugs and tickets? What's the right balance
between form, ceremony, review, blindness, efficiency, productivity?" and "how much FASTER would it have also been in
time?"

Evidence and sources: `audit.md` beside this page. Spend is in weighted tokens; M is a million.

## What I see

- **The machine is full, and that is where the time goes.** In 7 days: 1,065 helper runs, 1,439M tokens, 1,157
  run-hours [MEASURED]. The load line leaves room for about 7 live runs; the week used 98% of that room. At 98%, work
  waits. A ticket's wait before any run touches it is **70% of its lead time** (median 17 min, mean 5.7 h); the work
  is 30% (median 47 min) [MEASURED].
- **So every run that need not exist costs twice:** its own tokens, and the wait of all the work behind it. If the
  machine runs at 84% instead of 98%, the mean wait falls from about 6 h to about 0.6 h [ESTIMATE, a queue formula
  that matches the measured wait to within a third].
- **Half of the week's tickets were made by review, not by a fault or by you.** 1,174 tickets filed: 482 are "read
  this fix with fresh eyes" tickets and about 90 are review tickets for new pipeline code. 185 came from your words
  [MEASURED].
- **A mod version waits about as long as it is worked.** Explosive Knockback 0.2.0: 41 h from lock to pass = 19.8 h
  of runs + 2.8 h yours + 18.4 h of waiting between runs. Gimme Some Slack 0.2.0: 36.6 h = 17.1 h + 7.2 h + 12.3 h
  [MEASURED / READ].
- **About 45% of the spend keeps the pipeline itself** (its code, records and machines), 55% builds or tests the
  game [MEASURED by a rule on names; rough]. 63% of the fresh reads read pipeline code.

## The collapses, largest gain first

| collapse | we pay today | we get for it | after | we risk |
|---|---|---|---|---|
| **The fresh read of a fix happens beside the run that made the fix**, by a fork of a prepared reader. No ticket. | 482 tickets a week (41% of all); 67 cold reader runs, 60M, 30 h; the read comes 2.3 h (median) to 8.8 h (mean) after the fix | 141 files a week where the reader found and fixed a real second fault, in about 1,075 reads. The read is worth it. The ticket is not: 3 of 4 are closed by bookkeeping | the read ends minutes after the fix; 482 fewer tickets; about 45M and 28 run-hours saved | a reader that is not blind; the design of today names the guard |
| **One run carries a mod version across its stages**; a program reads each stage exit. (Your design of today; none of it is built.) | 39 steward and confirm runs a week, 31M, 28 h; 12 to 18 h of waiting in a version | no catch recorded for the steward runs | a version in about 22 h, not 37 to 41 h | a long run holds a game or a slot: unmeasured |
| **In-game tests run only the checks that the change touches.** | in-game is 55% of a version's tokens and about 12 h; 199 of 221 checks were planned for the small increment of Gimme Some Slack 0.3.0 [READ] | real mod faults, but only from checks of what changed | an increment: 1 to 2 h in the game, not 12 [ESTIMATE] | a change that reaches a check by a path nobody read; your walk shows it |
| **Your pass is recorded from any stage, by one command. Nothing sends a mod back from "his walk".** | 5 times a mod was sent back to in-game tests after its walk brief (1 to 19.5 h each); 9 refusals of a stage move in the week, your pass of today among them | nothing: you had walked the build | your pass on the record in seconds; the walk is in front of you hours sooner | a walked build that differs from main; a note says so |
| **Shape and work are one run. A program drops old tickets; no run reads them again.** | 65 shape-only runs, 52M; 45 runs to re-read old tickets, 59M, 64 h | 27 old tickets dropped, 29 closed, 22 new ones filed | 111M and about 90 run-hours saved | an old true defect is dropped; it returns as a failure |
| **The publish door runs what the change can break.** Form faults repair themselves. A pipeline change runs the tests that read the changed file; the rest run at night. | 337 refusals a week; 169 undid a run's commit; a pipeline change waits 9 to 32 min on 150 to 240 tests and drives the load to 43 on 14 cores [READ] | 11 of the 337 (3%) were a test that found a wrong result | pipeline code on main in 1 to 2 min; the load peaks go | a red on main for up to a day; a revert undoes it |
| **Half the rule text that every run loads.** | `CLAUDE.md` is 82 KB (30 KB a month ago); with your user-level file, about 10% of all spend is reading rules [ESTIMATE] | it is not a check | about 70M saved (5%); no time saved | a run breaks a rule it no longer reads; that rule's gate still stands |
| **A run that closed its own ticket tells the Conductor nothing.** Delete the lease, the preflight at the claim, and the "three theories" clause. | 1,784 run-end lines (2.2 MB) to the Conductor log; 853 preflights, at least 751 "fail", none stopped a run; 1,702 lease landings | none recorded | a wake that names only what needs the window | a quiet run that hid a fault; its ticket and commit remain |

Together [ESTIMATE]: **17% to 22% of the spend, and 13% to 15% of the run-hours**. The second figure matters more.

## How much faster

| | today [MEASURED] | after [ESTIMATE] | the arithmetic |
|---|---|---|---|
| a ticket, mean | 8.5 h | about 3 h | work 2.4 h + queue 0.6 h; the queue was 5.7 h |
| a ticket, median | 2.05 h | about 1 h | work 47 min + a few minutes of queue; the fresh read no longer adds a second ticket |
| your order to a closed ticket | median 1.5 h, mean 4.6 h | about 1 h, mean about 2 h | the same queue |
| a MINOR mod version, lock to pass | 37 to 41 h | about 22 h | the waits between runs go (12 to 18 h); your own time stays |
| a small increment of a passed mod | over 18 h, and the pass not recorded | about 10 h, pass recorded | the 8.5 h of build runs as measured + 1 to 2 h of touched in-game checks; a change that fits Tweak lands in minutes (8.97 min measured, 355 s of it a queue [READ]) |
| a fix of pipeline code, commit to main | 11 min median, up to 32 | 1 to 2 min | the wide test run moves to the night |

In short: **the list about 2 to 3 times faster, a mod version about 2 times faster, pipeline code on main 5 to 10
times faster.** A cold start is 10% to 20% of a ticket's work time and 16% to 41% of a version's tokens [READ]; the queue is
the larger loss.

## The balance

- **Three things hold the noise floor, and all three are cheap inside the working run:** a test written with the
  change and seen red first; one fresh read of a code fix by a reader that did not make it; your walk. The in-game
  test is the fourth: true and dear, so run it only on what changed.
- **These only move work:** steward and confirm runs, shape-only runs, re-reads of old tickets, run-end notes, the
  lease, the stage record as a gate on your word, the second walk brief.
- **These make the tickets that they then process:** the fresh-read ticket, the review ticket for new pipeline code,
  the filing gate (366 refusals in the week), the publish form lints, and the pipeline's own code, which takes most
  of the fresh reads.
- **A rule for the next case. Ask three questions of any ceremony:**
  1. What wrong result did it catch in its last hundred uses? If none is recorded, delete it.
  2. Can it run in seconds inside the run that holds the context? If yes, it runs there. It never becomes a ticket.
  3. Does it stop work for anything other than a wrong result? Then it repairs or it prints, and the work goes on.
- **Blindness is worth a cold context at three points only:** the read of a code fix, the one blind round on new
  bars, and your walk. At the first two, a fork beside the run gives the same blindness without the ticket.

## What I would do first

1. **Stop filing the fresh read as a ticket.** Start the reader beside the fixing run (ticket 2 of today's design).
   It removes 41% of the tickets and keeps every catch.
2. **Make your word and the delta rule win over the stage record:** one command records your pass from any stage,
   nothing sends a mod back from "his walk", and in-game tests run only the touched checks.
3. **Take run-hours off the machine until it runs near 85%:** no shape-only runs, no re-read runs for old tickets, no
   steward runs, and the wide publish test run at night. The queue then falls by about ten times.
