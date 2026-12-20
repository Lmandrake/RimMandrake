# The Pipeline, the Solo runs and WholeGame: what each spends and what each achieves

Written 2026-12-20, about 10:00 AM PST, by a read-only Fable 5.2 helper on the line
`RIMMANDRAKE_REPORT_PIPELINE_SOLO_WHOLEGAME_CONCLUSIONS_FIRST`. It answers Mandrake's words of 9:26 AM PST the same day.
A fresh Opus 5.5 judge (`RIMMANDRAKE_JUDGE_PIPELINE_SOLO_WHOLEGAME_REPORT_FRESH_EYES`) checked every conclusion against
its data the same day and corrected the overstated ones in place.
The three methods compared:

- **The Pipeline**: the Maturation Pipeline of RimMandrake, 2026-11-14 until its stop on 2026-12-19.
- **Solo**: HanSolo runs, 2026-12-16 onward. One agent builds one mod from a one-page vision and a few bars, and fresh
  review runs check it. For the five older mods, a script of the Conductor (the "steward chain") ordered the reviews and fix passes.
- **WholeGame**: one Fable 5.2 agent that chooses, starts and steers Solo runs, 2026-12-19 4:15 PM PST onward (one
  session of about 17 hours at the time of writing; still running).

Spend is in weighted tokens (`weighted_v2`). "M" is million, "B" is billion. The numbers are in the appendix only.

## Summary

- **Solo gets far more for its spend than the Pipeline did, up to the point where the mod is ready for your walk.** A Solo
  line brings a mod to "a fresh reviewer passes every bar in the live game" for roughly a fifth to a tenth of what the
  Pipeline charged to the same mod (on four of the five mods both worked; Graffiti is the exception, conclusion 6), and
  in hours to a day, not weeks. The Pipeline spent about three times more again on work other than its mod versions
  (its own repair, art, operations) than on the mods.
- **By the one count that decides (walks that you passed), Solo has not yet shown it is better.** The Pipeline's record
  is 13 passed versions in 24 days. Solo's record is one clean pass and one provisional pass in four and a half days,
  with about nine walks staged and waiting for you. No Solo walk failed outright (the Graffiti walk of 12-19 asked for
  one more fix round before the next walk); most walks were not taken. Your walk hours are now the limit, not tokens,
  games or agents.
- **WholeGame adds something neither other method had: it chooses work from the played game.** Its own cost is small
  (about 6% of the fleet that it runs). In 17 hours it found the largest defects on record for the least spend: the game
  had never been loaded whole on RimWorld 1.7, and on the old start save no Jawa survived an unattended first week. Its
  weakness is the same thing turned around: when WholeGame misreads your intent, it spends a whole builder on the misreading (Arms; the opening
  that was really a theft).
- **Good and bad, in one line each.** The Pipeline was good at recording and at reaching your walk with a checked build,
  and bad at cost, speed and at spending your attention on the machine. Solo is good at building fast and at finding
  faults live, and bad at knowing when it is done: its builders overclaim, and its review loop never ends without a
  rule. WholeGame is good at choosing and at running many lines for little overhead, and bad at intent that is not yet
  written down and at obeying its own prose rules.

## Conclusions

Each conclusion says how sure it is, what it rests on, what to do, and what would change it.

### 1. Do not restart the Pipeline; keep the six things that it got right. **Firm.**

- The claim: everything around the Pipeline's mod work (its own repair, art, operations) cost about three times what
  the mod work cost, and the mod work was itself several times dearer than Solo's.
- Evidence: the Conductor's log records about 3.4B through detached helper runs in the 25 days 11-21 to 12-15. About
  0.63B of that is mod-version runs; the mod versions were charged about 0.92B in the same days, so about 2.8B went to
  other work. Since the repo began (08-13, so not only the Pipeline era), 56% of all commits touched only pipeline state
  and 11% touched a mod's source (WholeGame's `research/PIPELINE_EVIDENCE.md`).
- What the Pipeline got right, and Solo already reuses: your walk as the only verdict; short bars in a player's words;
  a fresh reader who did not build the thing; a small mod list for a fast game; the bridge and the game tools; a spend
  figure for each run.
- What would change it: nothing in this data. The model confound (conclusion 9) changes how much of the gap is the
  method, not its direction.

### 2. The real limit is now your walk. Spend your hours there first. **Firm.**

- The claim: Solo produces walk-ready builds faster than they are walked. More builders will not produce more passed mods.
- Evidence: walk requests stand for Shared Work Spots, Graffiti, Moving Dunes, Pyrelands, FlowWorks, Explosive
  Knockback, Wrecked Machines, the Stillsand and the theft opening, plus the balance pages. Verdict files exist for
  three Solo walks only (12-16, 12-17, 12-19).
- Do: take the walks that have had a fresh review with nothing "a player would mind" (Moving Dunes, Shared Work Spots,
  Graffiti, Pyrelands first). Let lines stop when they reach that state. Do not start new builders to fill the time.
- What would change it: if you want breadth before depth (many drafts, walked later), then more builders are right, and
  the walk queue is accepted as a stock, not a fault.

### 3. Whether a clean fresh review predicts your pass is unknown, and it is the most valuable thing to learn next. **Unknown.**

- The claim: every Solo "ready" rests on a model reviewer. Nobody has measured how often you agree with it.
- Evidence for worry: the Pipeline's checks did not predict you well. FlowWorks 0.1.0 came back from your walk four
  times; Gimme Some Slack 0.4.0 failed two walks after its gates; you said on 12-14 that the judging was not living up to
  "would a player care?". Evidence for hope: Solo reviews play the game by hand and find faults a player meets; Shared
  Work Spots passed on its first walk. That is one case, on a small mod with no art.
- Do: after each walk, record one line: what the last review said, and what you found that the review missed. Five or
  six walks give the first real figure.
- What would change the method: if your walks keep finding faults a player would mind after a clean review, the review
  brief is wrong, and more review rounds will not repair that.

### 4. A builder's "all bars pass" is not evidence. Keep one fresh review before anything reaches you. **Firm.**

- Evidence: all six WholeGame builders said that every bar passed. Fresh reviews then failed 7 of 10, 5 of 9, 6 of 10,
  5 of 18, 2 of 14 and 6 of 14 bars. The chain's early reviews of the older mods also failed bars (Pyrelands 3 of 30,
  Moving Dunes 3 of 15, FlowWorks 5 of 106). A first review cost between about a tenth and a half of what its builder
  had spent by then.
- Do: never drop the first review to save tokens. It is the cheapest fault-finder on record.
- A related finding of WholeGame: builders "fly" and "click" through bridge calls that a player has no button for. A
  review must play by hand, and a builder's own walk check should too.

### 5. Review loops need a stop rule. Without one, a third of the spend buys polish that nobody asked for. **Firm.**

- Evidence: reviews are about a third of all Solo spend. The chain ran three to nine review rounds on each older mod
  (six or more on Shared Work Spots, Graffiti and Moving Dunes) and had no stop count. Bars all pass within two to four
  rounds where they get there (FlowWorks has not, after four); findings never reach zero (one to seven new ones each
  round, mostly polish). Shared Work Spots was accepted by you at 7.4M and then received about three times that again
  in reviews and fix passes, for one added bar. You said on 12-18 that the remaining Fable should build new function
  "more than just quest for bugs".
- Do: adopt WholeGame's rule for every line, the chain's lines included: at most two reviews after all bars pass, then
  the line stops and waits for your walk, with its open polish listed.
- What would change it: a walk in which you mind the polish that the rule left open.

### 6. Compare like with like, and Solo's advantage is real but smaller than the headline. **Tentative on the size.**

- The same five mods on both sides: the Pipeline charged 44M to 331M to each; Solo spent 13M to 77M on each and took
  each further (more bars, RimWorld 1.7, new features).
- The confounds, all of which favour Solo: every Solo line on an older mod started from the Pipeline's code, scenes,
  art and designs; Solo's bars were rewritten shorter; Solo builders are mostly Fable 5.2 and the Pipeline ran mostly
  Opus 5.5; part of the Pipeline's figures are in an older token unit; Solo's figures are partly floors.
- One case that runs against the headline: Graffiti cost the Pipeline about 44M for version 0.1.0, which you passed.
  Solo has spent about 77M on Graffiti (about 32M of that on the blind-review experiments) and holds one provisional pass.
- Do: quote "five to ten times cheaper to a reviewed build" only with these confounds named. The only Solo builds that
  started from nothing are Shared Work Spots (small) and WholeGame's FirstLanding, Arms and Balance (none walked).
  Moving Dunes and the Stillsand started from older RimMandrake mod folders that the Maturation stages never worked,
  though Moving Dunes builds on Ignition's ash layer, which the Pipeline did work (Ignition 0.1.0 passed).
- What would settle it: one middle-sized mod with art, built Solo from a vision alone, walked by you. The Stillsand
  (about 32M, review 2 done, walk staged, built to a design that existed) is the nearest thing to that today.

### 7. Start from the whole game, played. It finds the largest faults for the least spend. **Firm.**

- Evidence: the FirstLanding line, in its first hours, made the first full-list load on RimWorld 1.7 on record, showed
  that every Jawa died before day 7 in three unattended runs on the old start save (its work types were all off; with
  them on and food given, 12 of 12 lived a week, and the theft's week ends with 4 of 6 alive), and listed what is absent
  from the first week (the Empire's clock never runs; a landing on a Leaning Scrub tile freezes the game). The Balance
  line found that a creature's own armour stops almost nothing in the present game. Four months of per-mod gates could
  not see any of these, because each gate looked at one mod on a small list.
- Do: keep one "spine" line always alive on the full list, and choose mod work from what a player meets there. Keep
  small lists for building; they are still the fast game.
- What would change it: nothing here; this is the clearest result of the three days.

### 8. WholeGame is worth keeping as the chooser, with your intent as its input before it commissions. **Tentative (one session).**

- For it: orchestration cost about 6% of its fleet. It gave six lines a stop rule, moved fix batches from Fable to Opus
  when the accounts fell, obeyed your rulings within the hour, checked quotes before they reached you (13 of 38 were not
  your words), and kept one page for you instead of a stream.
- Against it: it commissioned Arms to set numbers for the whole game from recorded laws (about 22M, now a parked
  draft), and it read the theft as backstory, so FirstLanding built a landing camp that your two cards of 12-20 replaced.
  It gave two runs one contested game each; one waited 4.6 hours beside a free game. It broke rules that it had itself
  written as prose.
- The pattern: WholeGame is right where the answer is in the game or the files, and wrong where the answer is in your
  head. Your two cards overnight were the cheapest and most valuable inputs of the session.
- Do: before WholeGame starts a line that sets anything game-wide (numbers, the opening, lore, art style), it shows you
  one paragraph of its reading and waits for a word or a default time. Mod lines need no such step.
- What would change it: a second and third session. One night cannot show whether its choices get better.

### 9. The model and the method are confounded; only one test would separate them. **Unknown.**

- The Pipeline ran mostly Opus 5.5; Solo builders are mostly Fable 5.2. The first Pipeline pass came 11 days after
  Fable 5.2 arrived and 7 days after the stage system. No record can say how much of Solo's gain is Fable and how much
  is the missing process.
- The partial evidence: Opus under Solo did useful work (FlowWorks phase A, most reviews, the fix batches since 12-20),
  so the method helps Opus too. How much is unmeasured.
- Do, if the answer matters to you: run one new mod Solo on Opus only, beside one on Fable only. Otherwise use Fable
  for first builds and intent-heavy work, Opus for reviews and fix batches, as WholeGame now does. Whether an Opus fix
  batch is as good as a Fable one is not yet measured.

### 10. HanSolo is starting to grow its own factory. Hold the line that WholeGame wrote. **Tentative warning.**

- Evidence: in three days the RimMandrake side ran about 12 helper runs (about 16M) to build HanSolo harness parts:
  labels, walk signs, account choice, sync, a batch gate, a recall store, five checkers. Each answers a real fault. That is
  exactly how the Pipeline's rulebook grew: one rule for each failure. The spend is still small (about 4% of Solo's).
- The tension: four of WholeGame's wrong calls broke rules that existed only as prose, which argues for programs. The
  Pipeline shows where "a program for each rule" ends.
- Do: keep WholeGame's own test ("no rule, file or tool until its absence has cost something twice"), and count harness
  spend against mod spend each week. If the harness share passes about 10%, stop and prune.

### 11. Your attention moved from the machine to the game, but its amount is not yet lower. **Tentative.**

- Evidence: in the Pipeline era many of your recorded words corrected the machine ("Keep SteveDesktop busy. Man I'm
  tired of saying that."). In the Solo days your words are about the game: the theft opening, the balance talk, what a
  walk is for, fix everything in one batch. The count of recorded words per day did not fall (about 40 to 90 a day on
  12-16 to 12-20, in `said.jsonl`; the Pipeline era's count is in another record, the ledger's rulings, about 20 to 120 a
  day, so the comparison is rough).
- Do: nothing yet. If the count stays high after the walk queue is cleared, read what the words are about before
  judging it. Words about intent are the work that only you can do.

### 12. Waiting is the main pure waste in Solo, and it has two cheap cures. **Firm.**

- Evidence: runs waited hours on one named game while another was free; a two-hour wait let the prompt cache expire, and
  two wakes that did nothing cost about 1.9M.
- Do: give every run two games it may take; never block longer than about 50 minutes in one command. Both are already
  passed to the runs as notes; the first is worth a check by program because it has cost twice.

## What the data cannot tell

- Whether a Solo-reviewed build passes your walk as often as a Pipeline-gated build did (conclusion 3).
- How Solo does on a large new mod with art and no Pipeline ancestry (conclusion 6).
- How much of Solo's gain is Fable 5.2 (conclusion 9).
- The Pipeline's true total spend. Three partial records overlap and use two token units; "above 3B" is an estimate.
- Whether Solo-built code stays healthy after thirty sessions. Reviews report regressions and half-fixes in most rounds;
  nobody has read the code of a long Solo line for rot.
- Whether WholeGame's choices improve with sessions. There is one session.

## Appendix: the numbers behind the conclusions

All figures weighted tokens, read 2026-12-20 about 9:40 AM PST. Solo figures marked "floor" leave out some subagent spend.

**The Pipeline.** Source: `design/concepts/<Mod>/version/run_spend.jsonl` and `stage_record*.json` in RimMandrake; the
Conductor's log `/mnt/d/ClaudeWork/rimmandrake/conductor/log.md` on Archmagi.

| What | Figure |
|---|---|
| Charged to mod versions, 11-14 to 12-16 | about 1,006M in `weighted_v2` plus about 253M in the older `weighted_v1`; 515 runs, 709 hours of run time |
| Detached helper runs in the Conductor's log, 11-21 to 12-15 | about 3.45B in 2,130 runs, about 137M a day. The overlap with the mod runs is measured: 238 of the 330 mod-version runs of those days (0.63B of their 0.92B) are in the log; the other 92 (0.29B) are not. So about 2.8B went to work other than mod versions |
| Versions that you passed | 13, of 8 mods, 11-20 to 12-13 |
| Days from a version's first stage move to its pass | 1 to 21 (Graffiti 0.1.0: 21; FlowWorks 0.1.0: 15, with 4 returns from your walk) |

**The same mods under both methods.** Pipeline figure = v2 + v1 rows for all its versions of that mod. Solo figure =
builder + reviews.

| Mod | Pipeline spend and result | Solo spend and result |
|---|---|---|
| FlowWorks | 331M: 0.1.0 passed; 0.2.0 (81 bars) waited at your walk from 12-11 | 66M (43M builder, 23M in 4 reviews): 0.3.x, 106 bars, 104 passing at the last fresh review; not walked |
| Pyrelands | 241M: 0.1.0 and 0.2.0 passed; 0.3.0 unfinished | 39M: 30 of 30 bars at the last fresh review, on 1.7; not walked |
| Explosive Knockback | 182M: 0.1.0 and 0.2.0 passed; 0.3.0 unfinished | 16M (under WholeGame): 0.4.1 on 1.7 with the air wave, 13 of 14 bars at review 2; not walked |
| Wrecked Machines | 84M: 0.1.0 passed | 13M (under WholeGame): 0.2.1, review 2 running; not walked |
| Graffiti | 44M: 0.1.0 passed | 77M, of which about 32M blind-review experiments: 0.3.9, all bars passing at reviews 037 and 038; one provisional pass (0.2.0) |

**Solo lines with no Maturation Pipeline spend on record.**

| Line | Spend | Result |
|---|---|---|
| Shared Work Spots | 7.4M to your first-walk pass (12-16); 30M to date | 0.3.x, 8 of 8 bars, 9 reviews |
| Moving Dunes (with Ignition) | 28M | 0.2.6, 15 of 15 bars, 6 reviews; not walked. Ignition, which it extends, had 56M of Pipeline spend and a passed 0.1.0 |
| The Stillsand (under WholeGame) | 32M | 0.1.1, 15 of 18 bars at review 2; not walked |
| FirstLanding (under WholeGame) | about 34M (floor) | full list loads on 1.7; the theft opening built; review 2 failed 5 of 9 bars; last fix batch running |
| Arms and Balance (under WholeGame) | 22M and 20M | Arms: a parked draft. Balance: graphs and the talk pages, after two reviews |

**Totals for Solo, 12-16 to 12-20.** About 415M: builders 278M, reviews 129M (32%), WholeGame itself 8.3M.
Of that, WholeGame's fleet (itself, six builders, their reviews) is about 146M in about 17 hours; the five chain-run
mods are about 239M; sound experiments (Droid Voices) 33M. The Gemini audio run is not measured in this unit.
HanSolo harness work by RimMandrake helpers, 12-18 to 12-20: about 16M in 12 runs (the Conductor's log lists 15 runs
with HANSOLO or SOLO in the line, 17.6M; two only started chain reviews and one wrote this report).

**Where to read more.** WholeGame's own pages on Archmagi: `/home/mandrake/hansolo/runs/WholeGame-20261220T001505Z/outbox/`
(`FOR_HIM.md`, `HOW_I_RUN_IT.md`, `LESSONS_FROM_THE_PIPELINE.md`) and `research/PIPELINE_EVIDENCE.md` beside them. The earlier
study: `/home/mandrake/dev/MandrakeWorkflows/design/research/Pipeline_vs_Solo/REPORT.md`. The measured assessment of
WholeGame's first seven hours: `design/specs/2026-12-19-hansolo-learning-loop/assessment.md` in RimMandrake.
