# Blind efficiency audit of the two pipelines: the evidence

Reviewer: Fable 5.2, a detached run for the item `RIMMANDRAKE_AUDIT_PIPELINES_BLIND_BY_FABLE_GEMINI_REPORT_UNSEEN`,
2026-12-01. The page for the owner is `one_page.md` beside this file.

**The wall.** Before any reading, this run deleted `design/specs/2026-12-01-efficiency-audit/` from its clone (the
deletion is not landed). Each script that read the ledger dropped every line that names the two closed items. The run
opened no file of the Gemini scratch folder, no Claude transcript, and no line of the Conductor log from the first
line stamped `2026-12-02T00:00Z` (4:00 PM PST) on. Seen of the other report: nothing of its text. Three things came
near it and are named here: the brief quotes his sentence "I hear 1/3 of spend reduced, 600 fewer tickets"; the brief
sent this run to `design/specs/2026-12-01-tweak-process/publish_door.md`, a page that Gemini wrote for the Tweak
build (another item), and its publish figures are cited below as [READ]; one publish job record of 4:51 PM PST shows
the subject line of the Conductor's ledger commit ("his order for a blind Fable efficiency audit and the merge of
both reports").

**Tags.** [MEASURED]: this run computed the figure from records. [READ]: this run read the figure in a page or in
code and did not compute it again. [ESTIMATE]: arithmetic on measured figures with an assumption that is named.
Spend is in weighted tokens (`weighted_v2`); `M` is a million.

**The window.** 7 days to about 4:50 PM PST 2026-12-01. Scripts and the data that they made:
`D:\ClaudeWork\rimmandrake\scratch\blind_fable_audit\` (`runs.py` to `runs4.py`, `led.py`, `pub.py`). Nothing reads
that folder; the figures that matter are on this page.

---

## 1. The size of the week [MEASURED]

| what | figure | source |
|---|---|---|
| detached runs that ended | 1,065 | Conductor log, lines `DETACHED RUN ENDED`, distinct units |
| their spend | 1,439M weighted tokens | the same lines |
| their wall time | 1,157 run-hours | the same lines |
| runs with a launch record that this run could class | 918 runs, 1,133M, 779 h | `D:\ClaudeWork\rimmandrake\dispatcher\detached\*.json` |
| median run | 797k weighted tokens, 38 min, 56 turns | launch records and result files |
| tickets filed | 1,174 | ledger shards, `file` events |
| tickets closed / dropped or superseded | 1,472 / 178 | ledger shards |
| ledger events | 15,255 | ledger shards |
| commits on main, of which ledger shards only | 17,026, of which 10,987 (65%) [READ] | `design/specs/2026-11-29-one-control-store/census.md`, table 4 (the 7 days to 11-29) |

- The spend of the Conductor window, of the Dispatcher, of Operations and of Codex and Gemini is not in these
  records: **unmeasured** here.
- **The machine is full.** The launch gates hold the load at 14 on 14 cores, and a run is counted as a load of 2
  (`src/RimMandrake/rimflow/list_dispatch.json`, `load_line`, `load_per_run`) [READ]. That is room for about 7 live
  runs, or 1,176 run-hours in a week. The week used 1,157 run-hours: 98% [MEASURED / ESTIMATE of the room].

### Where the classed 1,133M went, by the kind of run [MEASURED]

| kind of run (by the first line of its brief) | runs | M tokens | run-hours |
|---|---|---|---|
| a brief that the Conductor wrote by hand | 255 | 394.0 | 285 |
| worker of a work bundle | 87 | 159.4 | 104 |
| Workshop Pipeline: shape a ticket, and do it if small | 131 | 109.2 | 87 |
| a work bundle restarted in a fresh session | 27 | 82.0 | 55 |
| Maturation: offline build | 7 | 59.8 | 29 |
| Workshop Pipeline: onboard old tickets | 45 | 58.8 | 64 |
| runs on SteveDesktop with no brief file here | 185 | 57.5 | not recorded |
| LEFT OPEN continuation | 20 | 35.3 | 24 |
| mod fix from a mod ledger packet | 17 | 33.8 | 18 |
| Maturation: in-game acceptance | 7 | 31.4 | 21 |
| Maturation: steward run | 19 | 16.1 | 14 |
| Workshop Pipeline: work run / judge run / land a Codex result | 17 / 11 / 20 | 12.3 / 7.6 / 4.1 | 12 / 4 / 27 |
| other (road-back, blind challenge, repair, resume, quiet scan, nightly red, probe, unclassed) | 70 | 71.8 | 35 |

- By a rule on names (the mod of the run, the bundle name, words in the item name), 55% of the classed spend built
  or tested the game (361 runs, 619M) and 45% kept the pipeline, its records and the machines (557 runs, 515M)
  [MEASURED by a name rule; rough].

## 2. Lead times [MEASURED unless tagged]

### A ticket, from filing to close

| set | n | median | mean | 75th | 90th |
|---|---|---|---|---|---|
| filed and closed in the 7 days | 1,050 | 2.20 h | 8.75 h | 11.2 h | 25.5 h |
| the same, tickets that are not fresh-read tickets | 591 | 2.05 h | 8.46 h | 9.6 h | 25.7 h |
| filed on his words (`ownerSaid`), to first close | 166 (19 more still open) | 1.49 h | 4.57 h | 3.1 h | 12.0 h |

Split of the lead of the 430 tickets (not fresh-read) that a run claimed:

| part | median | mean | share of the summed lead |
|---|---|---|---|
| wait: filing to the first claim | 17 min | 5.67 h | **70%** |
| work: first claim to close | 47 min | 2.43 h | 30% |

- 425 of the 430 were never parked by a wait or a block before the first claim: the wait is a queue, not a hold.
  Their queue sums to 2,414 hours.
- For fresh-read tickets the queue is 80% of the summed lead (median wait 22 min, mean 3.0 h; work median 14 min).
- **A cold start inside the work part** [ESTIMATE]: the smallest whole runs of the week (a fix of a nightly red, a
  scan of one quiet file) take 5.8 to 9.8 min and 125k to 136k tokens at the median, and a launch that does nothing
  costs 14k to 36k. So a cold start is about 5 to 10 min of the 47 min (10% to 20%), and about 100k to 135k of the
  797k of a median run (13% to 17%). For a run on a mod, the design of 2026-12-01 measured 309k to 687k before the
  first new act (`design/specs/2026-12-01-stages-are-report-cards/design.md` §9) [READ].

### A fix, from its commit to main

| what lands | wall time | source |
|---|---|---|
| ledger shards only | median 11 s, mean 21 s (n=302, 2 days) | publish job records of the kept clones |
| mod or other code, no pipeline test | median 50 s, mean 154 s, 90th 423 s, longest 1,595 s (n=111) | the same |
| the same class, Gemini's count over 503 records | median 38 s; 16 of 78 waited for a slot, median 7.1 min, longest 21 min [READ] | `design/specs/2026-12-01-tweak-process/publish_door.md` |
| pipeline code that selects 158 to 240 tests | median 11.0 min, 8.7 to 31.7 min; load reached 43 to 47 on 14 cores [READ] | the same page |
| the first Tweak, on the ordinary door | 8.97 min, 355 s of it a queue [READ] | the brief of this run |

### A mod version, from its lock to his walk and to its pass

From `design/concepts/<Mod>/version/stage_record*.json` (the moves) and `maturation.py show` (the wall time of the
runs of each stage).

| version | lock to first "his walk" | lock to pass | wall time of its runs | his walk and his hold | the rest: pipeline wait |
|---|---|---|---|---|---|
| Explosive Knockback 0.2.0 | 38.2 h | 41.0 h | 19.8 h (48%) | 2.8 h (7%) | 18.4 h (45%) |
| Gimme Some Slack 0.2.0 | 29.9 h | 36.6 h | 17.1 h (47%) [READ] | 7.2 h (20%) [READ] | 12.3 h (34%) |
| Pyrelands 0.2.0 | 74.6 h | 76.7 h | 36.2 h | 47.9 h [READ] | cannot be split: the two overlap |
| Gimme Some Slack 0.3.0 ("one small increment") | not reached in 18 h | he passed it at his walk at 4:08 PM; the record could not take the pass | 8.5 h, 16.1M, still at offline build | | |
| Wrecked Machines 0.1.0 (a new mod) | not reached in 5.0 days | | 12.8 h of runs, 48.1M; at offline build for 4.5 days | | |

- The [READ] figures are from the design of 2026-12-01, §9. Its other measured lines: Gimme Some Slack 0.2.0 took
  16 runs and none crossed a stage; 7 of the 16 were boundary runs (steward, confirm, route, advance: 2.7 h, 4.0M,
  17%); the gaps at four measured stage moves were 23, 97, 246 and 412 min; FlowWorks 0.1.0 took 104 runs, 254.5M
  and 351 h, of which 23 boundary runs (15.7 h, 19.9M); the tokens spent before each run's first new act were 41%,
  16% and 26% of the three versions (upper bounds).
- The stage that costs most is in-game acceptance: 16.3M of 28.8M for Pyrelands 0.2.0 (57%), 26.4M of 47.9M for
  Explosive Knockback 0.2.0 (55%); 12.7 h and 11.8 h of run wall.
- **The bounce before his walk.** In five stage records the tick moved a mod from "his walk" back to in-game
  acceptance with the reason "in-game checks are owed before he walks", because the build under the walk moved:
  Pyrelands 0.1.0 (8.1 h from the bounce to the next "his walk"), Gimme Some Slack 0.2.0 (4.1 h), FlowWorks 0.1.0
  (10.1 h), Pyrelands 0.2.0 (1.1 h, ended by his word). A steward did the same to Explosive Knockback 0.1.0 because
  the mod's code had changed (19.5 h).
- **His pass against the stage record.** Pyrelands 0.2.0, 2026-11-29: three moves by the Conductor in 4 minutes
  (in-game to walk brief, walk brief to his walk, his walk to passed) after his verdict. In the 7 days the advance
  gate refused 9 times: `walk_build` 3, `order` 3, `owner_said` 2, `exit_met` 1
  (`D:\ClaudeWork\rimmandrake\refusal_contract\refusals.jsonl`). The newest is his pass of Gimme Some Slack 0.3.0:
  clause `judge_certificate`, "39 of 42 bars".

### His own waits

| from his order to | figure |
|---|---|
| a ticket filed on his words, closed | median 1.5 h, mean 4.6 h, 90th 12 h; 19 of 185 still open |
| a version in front of him, from his scope answer | 30 h, 38 h, 75 h (the three 0.2.0 versions); over 18 h for the small increment of Gimme Some Slack 0.3.0 |
| his pass on the record | 4 min of hand moves (Pyrelands 0.2.0), or refused (Gimme Some Slack 0.3.0) |
| the Conductor window after a restart | it wakes on 33 owed items, 28 dated waits and about 45 KB of print [READ, the brief] |

## 3. The map of handoffs

"Cold" means that the receiver is a new session that reads the rules and rebuilds the context.

### Workshop Pipeline (the ticket list)

| handoff | from, to | the record that carries the work | cold? | the week [MEASURED] |
|---|---|---|---|---|
| a finding becomes a ticket | any run, to the list | `file` event; the filing gate asks why the run cannot do it now | yes, later | 1,174 filed; 628 with a "not now" class: independent 488, no tool 45, owner act 39, other mod 28, fix unknown 20, files held 6 |
| the filing gate refuses | the gate, back to the same run | `filing_refusals` | no, same run | 366 refusals on 124 tickets: "wait or note names the Conductor or the owner and none of his five acts" 78, "fix-unknown names 0 theories; three are needed" 27 |
| a ticket gets a home and a shape | the tick, then a shape run | `home`, `shape` events | yes | 449 shape events, 350 of them "small"; 131 shape runs, 109.2M |
| shape, then work in a second run | shape run, to a work run | the ticket text | yes | 65 of the 131 shape runs did not close their ticket (52.2M); 66 did (56.9M) |
| old tickets are read again before work | the tick, to an onboarding run | `roles/list_onboard.md` | yes | 45 runs, 58.8M, 64 h; their acts: 46 shapes, 29 closes, 27 drops, 22 new tickets |
| tickets of one system go to one worker | the tick, to a bundle worker | the bundle state file | yes | 87 runs, 159.4M |
| a bundle goes on after a stop | a worker, to a new session | the bundle state file; "never in the old session" | yes | 27 restarts, 82.0M (3.0M each) |
| a run ends with work left | a run, to a fresh run | a `LEFT OPEN:` note | yes (44 fresh, 3 resumed) | 171 such notes from 123 runs; 16 name the account end; 47 continuations |
| **the fresh read of a fix** | the fixing run, to a reader run | a ticket (`fresh_reader.py file`) | yes | **482 tickets (41% of all filed)**; see §4 |
| the blind review of new machinery | the building run, to a reviewer | a ticket (`new_machinery_review.py file`) | yes | 90 tickets name it; 26 runs, 18.7M |
| a list judge | the tick, to a judge run | "Judge list item" | yes | 11 runs, 7.6M |
| the close | the run, or a tick that sees the outcome check hold | `close` event; gates: live promise, class guard, remainder | no | 1,632 close events; 450 by the two ticks |
| every run end | the run, to the Conductor | a line in the Conductor log, a wake file, a note on the ticket | the window reads it | 1,784 log lines, 2.2 MB in 7 days; 2,110 "DETACHED run" notes |
| a thing that no program can close | a tick, to the Conductor | `NEEDS CONDUCTOR` | the window | 215 lines |
| the claim | the run, to the ledger | `lease`, `claim`, `start`, each a landing | no | 1,702 lease events; preflight at the claim read "fail" on at least 751 of 853 claims and stopped none |

- Runs for each closed ticket [MEASURED]: 0 runs 348, 1 run 1,030, 2 runs 71, 3 or more 23. So 94 closed tickets
  took two or more runs.
- Of 765 finished runs with spend, 195 closed no ticket (271M of the 1,133M, 24%); 217 did not close their own
  ticket.

### Maturation Pipeline (a mod version)

| handoff | from, to | record | cold? | measured |
|---|---|---|---|---|
| his scope answer opens the version | Conductor or Designer, to the tick | `VERSION.json`, the stage record | | 0.3 to 4.3 h in preflight |
| each stage ends its run | builder, judge, driver, to the tick | the stage record | yes, each time | 16 runs for Gimme Some Slack 0.2.0, none crossed a stage [READ] |
| a steward confirms what a program read | the tick, to a steward run | "exit met, read and rechecked" | yes | 39 steward, confirm, route and advance runs in the 7 days: 31.1M, 28.1 h |
| a failed in-game line goes back | driver, to a ticket, to a fixer, to a new visit | road-back tickets | yes, and a cold game load | Explosive Knockback 0.2.0: one road back, 10.8 h to the next visit; FlowWorks 0.1.0: 14 visits |
| the fresh read of a mod fix | fixer, to a reader | a ticket | yes | inside the 482 |
| the walk brief | the tick, to a walk-brief run | arrival file | yes | 0.1 to 1.3 h; written again after a bounce (2 to 4 arrivals for three versions) |
| the bounce before his walk | the tick, back to in-game | "checks are owed before he walks" | yes | 5 cases, 1.1 to 19.5 h each |
| his pass | his words, to the stage record | `maturation.py advance` | | 3 hand moves, or refused |

The design `design/specs/2026-12-01-stages-are-report-cards/design.md` already removes the second, third and part of
the fourth row (one builder run across the cards; judges beside the run; a fork of a prepared judge). Its §14 says:
"Nothing here is built." `judge_beside.py` exists [MEASURED: the file is in the tree]; this run did not measure how
far it is in use.

## 4. Each ceremony: its cost and what it caught

| ceremony | cost in the week | what it caught | reading |
|---|---|---|---|
| The fresh read of a fix, as a ticket | 482 tickets; 67 reader-only runs, 60.0M, 29.8 h; they closed 109 of the tickets (0.55M each); the other 350 closed when a tick saw the file already read at its present bytes; median 2.3 h and mean 8.8 h from the fix to its read | **141 flags on 133 files** (the reader found and fixed a second significant thing) beside 934 clean marks (`infrastructure/state/code_review/`): about 1 read in 8 | The read earns its place. The ticket does not: three of four tickets are closed by bookkeeping, and the read comes hours late in a cold run. 63% of the files named in these tickets are pipeline code (546 of 860 path mentions), 37% mod code. |
| The blind review of new machinery | 90 tickets, 26 runs, 18.7M | unmeasured | |
| Publish: whole-tree checks and pipeline tests | 337 refusals in 7 days against 7,568 landings; 169 took the run's commit off HEAD; a pipeline-code landing runs 150 to 240 tests, 11 min at the median [READ] | 11 refusals (3%) were a red behaviour test, a candidate wrong result; 22 more have no test name. The other 304: form lint 120, conflict with another writer 101, stale generated file 23, push race 22, promise with no test 21, live state 5, other 12 [READ, `refusals_7d.md`, tallied here] | The door mostly refuses form, and each refusal is a repair turn in a run. The wide test run is also what drives the load over its line. |
| The filing gate | 366 refusals on 124 tickets | unmeasured; the refusals are about the form of the reason | It makes the run argue form before it may file or wait. |
| Preflight at the claim | on every claim | 0 stops in 853 claims; at least 751 read "fail" (692 of them for missing sections of the ticket text) | Pure noise. |
| The lease on a claimed ticket | 1,702 events, each a ledger landing | unmeasured | The process itself already says whether the run is alive (`alive.json`). |
| Steward and confirm runs | 39 runs, 31.1M, 28.1 h | unmeasured; the stage records show stewards that override a program ("the driver's exit_met false was only for ...'s fresh reader") | They read again what a program read. |
| Shape as its own run | 65 shape runs that did not do the work: 52.2M | unmeasured | 350 of 449 shapes said "small". |
| Onboarding of old tickets | 45 runs, 58.8M, 64 h | 27 drops and 29 closes of old tickets; 22 new tickets | A run each to learn that an old ticket is dead. |
| The blind round of a version | Pyrelands 0.2.0: 4.2M, 2.8 h of runs inside 40.8 h; Explosive Knockback 0.2.0: 6.2M, 2.7 h | the stage records name Problems fixed in most rounds; several rounds say "all test-strength" | Real finds, mostly about the strength of tests, not about the mod. Already cut to one round on new bars. |
| In-game acceptance | 55% to 57% of a version's tokens; about 12 h | real mod faults that only the game shows (the road backs name them) | The dearest stage and a true one. Its waste is the rerun of checks that nothing touched: 206 to 208 checks in each of four visits of Gimme Some Slack 0.2.0; 199 of 221 planned for the small increment 0.3.0 [READ, the brief]. |
| The build match before his walk | 5 bounces, 1.1 to 19.5 h each | unmeasured | The delta rule already says such rows still count. |
| The stage record as a gate on his pass | 9 refusals of the advance in 7 days | none: he had walked the build | The CHARTER says: "The owner's word closes, opens or overrides anything, instantly and without re-derivation." |
| The rules that every run loads | `CLAUDE.md` 82 KB (30 KB thirty days ago, 59 KB seven days ago; 59 commits to it in the 7 days), the user-level file 32 KB, the launcher's footer 13 KB, and the files that a brief tells a run to read first (two skills and the CHARTER top, 54 KB) | not a check | [ESTIMATE] About 30k tokens for the two rule files: written once (weight 2) and read from the cache on each of 56 turns (weight 0.05) is about 144k for a median Opus run, about 140M in the week over 1,065 runs (13% of them Sonnet, at half weight): about 10% of the spend. With the footer and the first reads (181 KB), about 16%. Chars per token is assumed 3.8. |
| The run-end relay to the Conductor | 1,784 lines and 2.2 MB of log in 7 days; 215 lines that call the Conductor; the wake of the window | unmeasured | The window reads the ends of runs that closed their own ticket with success. |

Machinery that the ceremonies stand on [MEASURED]: 629 Python files in `src/RimMandrake/rimflow/`, of which 414 are
selftests; 327 boundary pages; 48 timers; 68 files in `.claude/hooks/`; 1,310 lesson files.

## 5. The queue, and why fewer runs means faster work

- Mean run length: 1,157 h / 1,065 runs = 1.09 h. Room: 7 runs. Use: 98%.
- A queue with 7 servers at 98% use has a mean wait of 7.3 h by the standard formula (Erlang C) [ESTIMATE]. The
  measured mean wait of a ticket before its first claim is 5.7 h [MEASURED]. The formula and the record agree to
  within a third, so the formula is fit to say what a smaller load does:

| use of the machine | mean wait in the queue |
|---|---|
| 98% (now) | 7.3 h |
| 95% | 2.7 h |
| 90% | 1.1 h |
| 85% | 0.6 h |
| 80% | 0.4 h |

- The run-hours that the collapses of §6 take away: fresh-read runs 28 h, shape-only runs 20 to 43 h, onboarding
  64 h, steward runs 28 h, the re-reading part of restarts about 9 h: 149 to 172 h of 1,157, which is 13% to 15%.
  The use falls from 98% to about 84%, and the mean wait from about 6 h to about 0.6 h [ESTIMATE].
- Two limits of this estimate. The account quota also ends runs (16 LEFT OPEN notes name the account end), and it is
  not in the formula. A lighter publish door lowers the load more, by an amount that this run did not measure.

## 6. The collapses: arithmetic

| collapse | what goes | what stays | saved in a week | lead time after | what it lets through, and how it is seen and undone | size |
|---|---|---|---|---|---|---|
| **The fresh read happens beside the fixing run** (a fork of a prepared reader; no ticket) | 482 tickets, their claims, leases, closes and landings; 67 cold reader runs | the read itself, by a session that did not make the fix; the flag | 28 run-hours; about 45M (60.0M less 109 reads at 70k and the preparations [READ: 65k to 70k a fork, 174k a preparation]) | the read ends minutes after the fix, not 2.3 h (median) to 8.8 h (mean) | a fork that holds evidence of the work; the design's §6 names the guard. Undo: file the ticket again | medium; it is ticket 2 of the design of 2026-12-01 |
| **One run carries a mod version across its stages** | the runs between stages, the 180 s and 60 s tick waits, the cold reads of the mod | the cards, the blind round, the walk | 39 boundary runs: 31.1M, 28 h; the cold reads: 3M to 4M a version [READ, a guess of the design] | Explosive Knockback 0.2.0: 41.0 h to about 22 h (the 18.4 h of wait goes, 1 h of launches comes back). Gimme Some Slack 0.2.0: 36.6 h to about 22 h (12.3 h of wait and 2.7 h of boundary runs go) | a run that holds a game or a slot makes another mod wait: unmeasured | large; tickets 1 and 3 of the same design |
| **In-game acceptance runs only the checks that the change touches** | reruns of checks that nothing touched | every check of a first version; each touched check | for an increment like Gimme Some Slack 0.3.0: 22 of 221 checks; of a stage that is 55% of a version's tokens and 12 h | an increment: about 12 h of in-game time to 1 to 2 h [ESTIMATE, in proportion to the checks] | a change that touches a check through a path that the relation does not read; play and his walk show it | medium; the rule stands, the tick does not yet apply it (item `RIMMANDRAKE_NARROW_SLACK_STAGE_SIX_TO_CHECKS_THE_CHANGE_ALTERS`) |
| **His pass is recorded from any stage, in one command; no bounce before his walk** | the three hand moves; the refusals `order`, `judge_certificate`, `walk_build` on his word; the second walk brief | the record of what was not checked, written as a note | 1.1 to 19.5 h before a walk (5 cases); minutes after it | his pass on the record in seconds | a walked build that differs from main: the note names it | small |
| **Shape and work are one run; old tickets are dropped by a program, not read by a run** | 65 shape-only runs; 45 onboarding runs | the shape as the first step of the work run; his words and red tests keep an old ticket alive | 52.2M and 20 to 43 h; 58.8M and 64 h | no wait between shape and work (median 17 min, mean 5.8 h; n=9) | an old true defect is dropped; it comes back when it happens again, as a new ticket with a failure | small |
| **The publish door runs what the change can break** (form lints and stale generated files repair themselves; a pipeline landing runs the tests that read the changed file, the rest at night) | 304 of 337 refusals; the 11 min test run on each pipeline landing | the behaviour tests that read the changed file (13 to 20 of 150 to 159 [READ]); the pre-push guards | 169 undone commits and their repair turns: unmeasured in tokens; the load peaks of 43 to 47 | pipeline code on main in 1 to 2 min, not 9 to 32 | a red on main from a test that the door left out; the nightly finds it within a day; undo is a revert | medium; the Tweak door of 2026-12-01 is the model |
| **Half the rule text that every run loads** | about 57 KB of 114 KB | every rule that a program does not already enforce | about 70M (5%); with the footer and first reads halved too, about 8% [ESTIMATE] | none | a run that breaks a rule it no longer reads; the gate of that rule still stands | small to write, hard to keep |
| **A run that closed its own ticket tells the Conductor nothing** | about three quarters of 1,784 log lines and 2,110 notes | failures, his five acts, things that no program can close | the window's reading: unmeasured | the wake of the window shrinks | a good run that hid a fault; the ticket and its commit are still there | small |
| **Delete: preflight at the claim, the lease, the "three theories" clause of the filing gate** | 853 preflights, 1,702 lease landings, 27 refusals | the claim | landings and turns: small each | none | nothing recorded | small |

Sum [ESTIMATE]: 250M to 310M of 1,439M (17% to 22%) from the rows that have a token figure, and 13% to 15% of the
run-hours, before the lighter door and the narrow in-game stage are counted. The rows overlap little: each names
other runs.

## 7. Where a judge, a reader or a closer can appear beside the run

| place | today | beside the run | can a fork of a prepared session serve it? |
|---|---|---|---|
| the fresh read of a fix | a ticket, a cold run hours later | at the fixer's last commit | yes: the measured case (65k to 70k against 208k) |
| the blind review of new machinery | a ticket | at the builder's publish | yes: the same preparation as the reader, plus the page |
| the validation of a judge's repair | a new cold judge | at the repair | yes |
| the steward's confirmation of an exit | a cold run | none: a program reads the exit | not needed |
| the list judge of a ticket | a cold run from the tick | at the worker's close | yes |
| the walk-brief reader | a cold run | at the last card | yes, one preparation for a version |
| the close of a ticket whose gate refused (live line, class guard) | a second and third run | the gate hands the repair to the same run, which acts again | not needed: same run |
| a continuation after an account switch | a fresh run from a LEFT OPEN note | the same session resumed on the next account | not a fork: a resume; no blind boundary is crossed |
| the art judge before a sheet | a judge run | at the maker's last picture | yes |

## 8. What this run could not read or did not measure

- The spend and the time of the Conductor window, the Dispatcher, Operations, Codex and Gemini.
- What each steward run, each machinery review and each filing refusal caught: unmeasured.
- The time that a wide publish costs other runs through the load.
- The publish job records cover two days (the clones are reused); the 7-day refusal census is the work of the
  one-control-store run, read and tallied here.
- The classing of runs is by the first line of the brief, and the split between game and pipeline is by a rule on
  names: both are rough.
- 185 runs on SteveDesktop have no brief file on this machine; 122 of them carry no token figure.
