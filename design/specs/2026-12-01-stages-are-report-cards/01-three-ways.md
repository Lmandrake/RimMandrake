# Three ways to make a stage a report card, with the pick

Item `RIMMANDRAKE_MAKE_STAGES_REPORT_CARDS_ONE_RUN_COMPLETES_NO_REBIRTH`. Written 2026-12-01 by a detached BENCH run
(Fable 5.2), before the outside reviewer saw any of it. The method is `deep-design-3x2`: at least three different
ways, the reviewer's own answer taken blind (`02a-gpt-blind.md`), one critique (`02-gpt.md`), the claims measured
again, one merge (`design.md`). Each figure says **measured** or **guess** with a confidence.

## The problem

Today a mod version moves through the stages of the Maturation Pipeline by the death of one run and the birth of the
next. The tick (a 60 s program) starts a builder at the Offline build, a judge at the blind challenge, a live driver at
in-game acceptance, and a steward run at each boundary. Each new run reads the mod again. Each live driver loads the
game again. His words of 12:16 AM PST 2026-12-01: "Phases are report cards you can complete, not contracts to die and
be reborn for every phase. That's needless ceremony rather than rigor."

The outcome he wants, from his words of that night:

1. One builder context goes as far as it can: build, offline tests, in-game tests, repairs.
2. A judge is started at once beside the run, in a separate context, when a card owes one.
3. A judge that refuses fixes the fault. A new blind judge checks. The new judge can be the same judge "rewound" to
   before its look. The loop repeats until the work is right.
4. Only the delta is measured. A program finds a run that measures more.
5. His walk and his other four acts stay his.

What must not change: no builder judges its own work; no judge sees the builder's reasoning before its decision; a fix
is validated by a judge that did not make it.

Success, and its measure: for one mod version, the count of runs that end for a stage (target 0), the count of
boundary runs (target 0), the wall time between the end of work on one card and the start of work on the next (target:
seconds), the count of cold game loads for one stay at a game (target 1), and the tokens of one validation of a repair
(target: about one third of a cold start).

## What exists already (nothing here is built again)

| piece | where | what it gives |
|---|---|---|
| the builder role builds, tests offline and tests live in one context | `src/RimMandrake/rimflow/roles/builder.md` | the run already crosses from offline to in-game checks |
| the holder: one session resumed across runs of a pilot mod | `maturation_dispatch.holder_launch`, `modledger.resume_plan`, `modledger.json` (`holder_context_ceiling_tokens` 400,000; pilots: ExplosiveKnockback, GimmeSomeSlack, FlowWorks) | the packet and the session record that carry a run across a reload |
| the exit reading of each stage is a program | `maturation.py advance`, clause `exit_met` | a card that a program can read |
| the rule for which checks run again | `rerun_relation.py`, `build_match.py` | the delta |
| the program that flags a run that measures more | `overmeasure.py` (landed 2026-12-01, e1f78dc97d) | the watch on the delta, for in-game runs and Stage 6 briefs |
| resume or fresh, by measured cost | `design/specs/2026-11-25-sleep-and-resume/findings.md`, `left_open_continue.py` | when a session is carried on warm |
| the blind judge's own ledger shard, sealed at its end | `modledger.seal` | a judge record that no later run edits |
| a fork of a session | `claude --resume <id> --fork-session` (CLI 2.1.330) | the rewound judge; measured in this folder (`fork_readings.json`) |
| one driver per game, held by a process | `game_lock.py` | the game stays with a process tree, not with a session |

## Way 1: the warm relay (keep a run for each stage; make the handover cheap)

**How it works.** The tick stays the conductor of the stages. Each stage keeps its own run. Three things remove most of
the cost of a handover: the next run resumes the last session (`--resume`) while the prompt cache lives; a program
moves the stage when the exit reading is met, so no steward run sits at the boundary; the tick starts the next run at
the moment the last one ends, with no settle wait.

**Cost.** Small build: the holder code and the exit readings exist. Tokens: a warm resume spends a median of 320k
weighted before its first new act, against 414k for a fresh run (measured, 24 and 16 Opus runs,
`sleep-and-resume/findings.md`).

**Where it fails.**
- A resume is warm only within about 50 minutes of the last request. The measured gaps at stage moves are 23 to 412
  minutes (measured, Gimme Some Slack 0.2.0). A cold resume spends a median of 869k (measured, 9 runs): more than a
  fresh run.
- The game lock belongs to a process. The run that ends frees the game. The next run loads it again. (Corrected
  after the critique: this is not a cost of Way 1 itself. A unit that holds the game across the two runs removes it,
  as in Way 2. With that unit, Way 1 is a fallback if the reload of Way 2 proves unreliable.)
- "At the moment the last one ends" needs a launch on the event of a run's end. With the 60 s tick alone, a run that
  ends one second after a tick waits 59 s. That is build cost.
- A blind judge cannot resume the builder's session. So the judge's cold start stays.
- The run still dies and is born again at each stage. This is the ceremony that he ruled out.

**Best when:** the stops between stages are real (a different machine or account for each stage) and short.

## Way 2: one builder run, with judges beside it (the pick)

**How it works.** One builder run holds the mod version from the first build card to "ready for his walk". A stage is
a card: a program reads its exit condition at any time. The run works the cards in the order that the conditions
allow. When a card owes a judge, the run calls one program. That program builds the judge's packet from fixed inputs,
starts the judge in its own room (a fork of a prepared judge session where one exists) and returns the verdict. A
judge that refuses fixes the fault, test first; the next fork validates the result. When the run's context is large,
the run saves its state and a fresh session goes on inside the same unit, so the clone and the game stay. The tick
reads cards, starts a run only for a mod that has none, and starts a judge that a card owes and nobody asked for.

**Cost.** Middle build: one new program for judges (prepare, fork, packet, verdict, blindness check), a change of the
tick's launch decision, a reload inside the unit, role text. Tokens and time: see the claims table.

**Where it fails.**
- One context does the work in series. Two bars are not built at the same time.
- A long run carries a large context: each request reads the whole context at 0.05 weighted per token.
- If the run dies, everything that it did not write down is lost. The notes and the ledger must be enough.
- The forks of one prepared session share one preparation, so they can share one blind spot.
- Added after the critique: if a look took a run slot, four builder runs that each wait for a judge would fill the
  four slots and no judge could start. So a look rides on its run's slot (`design.md` §4).
- Added after the critique: a judge that fixes while the builder goes on makes two writers. The fix needs a rule for
  who writes which file and which commit the next look judges (`design.md` §5, "One writer of a file at a time").

**Best when:** the cost is the handover and the cold start, and one mod's work is mostly serial. That is what the
measure of the three versions shows.

## Way 3: a standing team for each mod (several role sessions that stay alive)

**How it works.** Each mod version gets a small team that lives for the whole version: a builder session, a live
driver session that stays at the game, and a prepared judge session. A thin coordinator passes messages between them.
The builder builds bar 2 while the driver tests bar 1. Each context is smaller than one builder context.

**Cost.** Large build: a message protocol, a gate on every message between the judge and the others, two writers in
one clone. Tokens: several warm contexts, each read on every one of its requests, and each kept warm while it waits.

**Where it fails.**
- The driver does not hold what the builder knows. The cold read that he wants to remove moves inside the team: the
  builder must write its knowledge down for the driver at each handover.
- Every message path between a judge and a builder is a new way for the builder's reasoning to reach the judge.
- He asked for the shared builder context "as far as it will go". This way cuts that context in two at the game.
- Added after the critique: smaller contexts are not less spend. Each session carries the same bars, rules and mod
  background, and pays for them on each of its requests. And the driver can pass bar 1 on build A while the builder's
  change for bar 2 alters a shared rule in build B: without results bound to a build, the two passes do not add up.

**Best when:** the work of one mod is wide (many independent bars) and the games are free.

## Way 4 (from the reviewer's blind answer): an evidence graph with a scheduler

**How it works.** The unit is not a run but an obligation: one bar, one check, one judgement, each with the identity of
what it read. A program holds the graph. A change makes the evidence that it touches invalid. A scheduler starts work
for each obligation that is ready. A card is a view of the graph. Role sessions persist across jobs.

**Cost.** The largest build: a model of versioned artifacts, dependency tracking, transactions, a scheduler, recovery.

**Where it fails.** A wrong dependency keeps evidence that is no longer true. Too much invalidation becomes a full
rerun. The engine can cost more than it saves. The graph alone keeps no game loaded: it needs the same unit that
holds the game as the other ways. (Corrected after the critique: the cost is not all or nothing. Its first part, a
result that names the exact build that it read and counts only while that build's inputs stand, is small, and Way 2
takes it: `design.md` §5 "A verdict is about one build" and §8.)

**Best when:** many mods advance at the same time with frequent interruptions.

**What of it exists here already:** the test table rows with their build identity, `rerun_relation.py`, and the build
match are this graph in a small form. Way 2 reads cards from them. No new engine is needed for that.

## The pick: Way 2

- Way 2 is his ruling made exact. Way 1 keeps the death and rebirth. Way 3 cuts the builder context that he wants
  whole. Way 4 is a larger machine for a cost that the measure does not show.
- Way 2 takes two things from the reviewer's blind answer (`02a-gpt-blind.md`): a program, not the builder, controls
  what a judge is given; and the game is held by the run's unit, not by one session, so a change of session or a judge
  beside the run loads no game.
- Way 2 composes with Way 4 later: the line-item evidence that Way 2 reads is the start of that graph.

**What would change the pick.** A measure that shows one of these: (a) most of a version's wall time is serial build
work that a second builder could do in parallel (then Way 3 for wide mods); (b) a reload inside the unit loses work
more than once in ten reloads (then Way 1's resume, or smaller cards); (c) forked judges miss planted faults that cold
judges catch (then cold judges, and the loop of Way 2 stays).

## The claims that the pick rests on

A star marks a claim that would change the pick if it were wrong. Re-measured values are in `design.md` §9.

| # | claim | status | how |
|---|---|---|---|
| 1★ | No run of Gimme Some Slack 0.2.0 or Pyrelands 0.2.0 crossed a stage; in FlowWorks 0.1.0, 94 of 104 runs worked in one stage only | measured | `stage_record*.json` against `run_spend.jsonl`; 0 of 16 and 0 of 10 runs crossed a stage, 10 of 104 (FlowWorks 0.1.0). Restated after the critique: the first wording ("every automatic stage move") claimed more than the count shows |
| 2★ | Boundary runs (steward, confirm, route, advance) are 7 of 16, 4 of 10 and 23 of 104 runs, and 4.0M, 3.0M and 19.9M weighted tokens | measured | unit names in `run_spend.jsonl`. As a share: 4.0M of 25.5M by the run records (16%), 4.0M of 23.3M by the transcripts (17%) |
| 3★ | A fork of a prepared judge session holds the preparation, holds nothing of an earlier fork, and reads the preparation from the cache | measured for the transcript, on two forks | `fork_measure.py check`. This shows that a fork's transcript is separate. It does not show that files, tools or the game are closed: `design.md` §6 |
| 4★ | One judgement from a fork costs about one third of one from a cold start (65k and 70k against 208k weighted) and no fewer seconds (44 s and 73 s against 54 s) | measured, one case, n = 2 and 1 | `fork_readings.json`. With the preparation counted: two looks cost 310k against 416k (25% less); the break-even is 1.24 looks |
| 5 | A run spends a median of 309k to 687k weighted before its first new act | measured | transcripts of the three versions |
| 6★ | A context reload at 300k to 400k is near the cheapest point | guess, ~60% | a model: a segment starts at about 135k of context (measured), grows 3.5k per request (measured), carries at 0.05 per token; a reload costs about 300k (guess). Cheapest ceiling about 340k. The critique computed 205k: that is the growth of one segment, with no starting context; 135k + 205k = 340k |
| 7★ | A fresh validation of a fix reports a second significant fault in 16% to 25% of fixes | measured, on pipeline code, not on mods | 62 to 96 flagged fixes of 384 fresh-reader tickets since 2026-11-27 (34 flags name no fix; they are between 0 and 34 more fixes). A count of reported findings, not of wrong fixes |
| 8 | The game lock can stay with the unit across sessions | assumed from `game_lock.py run` (the lock lives as long as the command) | not run in this design |
| 9★ | The blind judge's inputs can be built by a program with no free text of the builder | assumed | the blind judge's brief is built by `maturation.py` today; the live judge's packet is new. After the critique: a packet with no builder text is not yet a blind judge; the room closes the rest |
| 10 | The token saving of one run is mostly the boundary runs; the builder's own context segments stay about as many as today's work and driver runs | measured parts, modelled sum; guess ~50% | context growth 2.07M over 592 requests (Gimme Some Slack 0.2.0) |
