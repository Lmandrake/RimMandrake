# One page: one run, report cards, and judges beside it

For Mandrake. The full design: `design.md` in this folder. Nothing here is built yet, except the fork measurement.
Figures say **measured** or **guess**. Tokens are weighted tokens. This page was written again on 2026-12-01 after the
blind review (`blind_review.md`: sound after nine changes; all nine are merged).

## Three questions that are yours

Each one is a place where the design met a ruling of yours. The design keeps your standing ruling until you answer.

**1. Who repairs a check that a judge finds wrong?**

- Your words: tonight, "Each judge that fails a mod also fixes it." On 2026-11-12: a flawed criterion goes to "a
  neutral fixer ... independent of the Judge itself so as not to bias towards pass = success". On 2026-11-20: "The
  agent that classes a check wrong repairs it in the same sitting".
- What the design does: the judge of a loop fixes the **mod**. A wrong **check, scene or bar text** goes to the
  neutral fixer, and then a new judge looks. A builder that repairs a check of its own mod owes a look by a new judge.
- Evidence for this reading: a judge that rewrites the check that it refused on can make its own refusal go away.
  On 2026-11-16 the Contagion judge marked all 25 of its own criteria sound.
- The other choice: the refusing judge also repairs the check, with both readings shown (red on a planted fault, green
  on the build). It saves one run each time a check is wrong.

**2. Does a look ever go back to a bar that your walk passed?**

- Your words (10:47 PM, 2026-11-30): "only about things that actually changed ... Don't burn my tokens on things we
  already knew."
- What the design does: a look is owed only for a bar that is new, changed or touched. The first look at the live
  game of Gimme Some Slack 0.3.0 reads its new and changed bars. It does not read the bars that you passed at 0.2.0.
- The edge: a change to a shared drawing file (a UI style) can change the picture of an old bar, and the old bar's
  check does not read that file. Then no judge sees that picture before your walk.
- Evidence: your walk sent FlowWorks back twice for faults of draw and UI after every check had passed.
- The other choice: a change to a shared drawing file makes every bar about what the player sees owe a look again
  (about one fork for each such bar).

**3. What does a killed run give back to the spend limit of its stage?**

- Your card of 2026-11-18: a run that the system killed is taken off the stage's spend limit.
- The problem: a run for a whole version, killed at hour 10 after 40M tokens, would get all 40M back, and its next
  launch would get the whole limit again.
- What the design does: only the tokens of the act that was in flight at the kill are given back. What the run
  recorded before that stays counted.

## What changed after the blind review

The reviewer (a fresh Opus that did not write the design) found nine faults, each with a concrete case. In plain
words:

| what it found | what the design does now |
|---|---|
| The judge's room would have held earlier verdicts (the mod's `polish.md`, old blind cycles, the names of planted faults). Or, without them, it held shared code as it was at the lock, not as judged. | The room is a plain folder with an allowed list of files, taken from the judged commit. Nothing else gets in. |
| At the live game the builder chose and timed the pictures. It could hand in the pictures of an older build, or leave one out, or change the scene during the look. | The program takes every picture that the scene names, stamped with the loaded build and the game tick. The program holds the game for the look. |
| "The judge fixes" went against your ruling of 2026-11-12 on flawed criteria. | Your question 1. The judge fixes the mod only. A new kind of look must be calibrated before its refusal starts a fix. |
| The build order was not safe for the live mod: a run for a whole version could not be stopped by your hold, got its whole spend limit back after a kill, and was never read for progress. | The first build ticket carries all three. Your question 3. |
| "The same fault came back" had no rule that a program could apply. Two bars about looks could undo each other up to the spend limit (250M). | A refusal carries a short key that a program compares. A new stop: two bars that take turns (A, B, A) on one file stop both. |
| A look at the live game would have judged bars that your walk passed. | Your question 2. |
| The builder could repair its own check with no judge reading the repair. | A repaired check owes a look by a new judge before it counts. |
| In the blind round, the judge that must write its tests from the bars alone had the code in its room. | That judge's room holds the bars, the kernels and the settings only. The code comes in after its tests are committed. |
| A pass on a picture could count on a later build after a change that altered the picture. | A look at a picture counts on the build that it saw. |

Two more things changed:

- **A fix is read once, not twice.** A fix that a new judge has read gets no fresh-reader ticket. Without this, the
  loop would have added a second read to each fix.
- **An hour with no progress raises a line and ends no run.** Measured: working runs went more than 60 minutes
  between two recorded acts 10 times in 1,373. A stop at one hour would have ended working runs.

## What you ruled, and what the design does with it

| your words (2026-12-01, about 12:08 to 12:30 AM PST) | the design |
|---|---|
| "Phases are report cards you can complete, not contracts to die and be reborn for every phase." | A stage is a card. A program reads whether it is complete. A complete card ends no run and starts none. |
| "shared builder context as far as it will go ... reloading context when needed" | One builder run holds a mod version from the locked bars to "ready for his walk": build, offline tests, in-game tests, repairs. At 400,000 tokens of context (your number) it saves its state, and a fresh session goes on inside the same unit. The clone and the game stay. |
| "summon the judge in a parallel space" | The run calls one program. The program builds what the judge gets, starts the judge in its own room, and returns the verdict. The builder writes no word of what the judge reads. |
| "Each judge that fails a mod also fixes it, then regenerates a new fresh judge." | The judge that refuses a fault of the mod becomes the fixer, test first. It may then ask the builder. A new judge validates. The loop goes on until a judge passes. |
| "rewind their conversation to ... just before checking the mod" | A judge session is prepared once: it reads its brief, the bars and the rules, and no work. Each look is a **fork** of that session. Measured: it works. |
| "DELTA passing evidence gathering only" and "It should be automatic." | After a change, only the checks and looks that the change touches run again. The over-measure program (landed tonight) also reads looks and reloads. |
| "until you're ready for a human walk" | Your walk stays yours. So do your other four acts, your holds and your stops. |

## Before and after, for the path of Gimme Some Slack 0.2.0

| | before (measured) | after |
|---|---|---|
| runs | 16; none crossed a stage | 1 builder run, its looks, 1 walk-brief reader |
| runs at stage boundaries (stewards) | 7 runs, 2.7 h, 4.0M tokens (17%) | none: a program reads the exit |
| tick time in launch and settle | 2.1 h | minutes |
| waits at 4 measured stage moves | 23, 97, 246 and 412 min (these hold your holds and slot waits too) | no wait for a move |
| cold deploys before a game visit | one for each driver run (3); median 3.7 min each, the load to a map and the staging UNMEASURED | one for each stay at a game; a C# fix still loads the game |
| the validation of one repair | a cold reader: 208k tokens, started by the tick | a fork: 65k to 70k tokens, started at once |
| tokens of the version | 23.3M | about 16M to 19M: **20% to 30% less** (guess, ~50%) |
| wall time of the version | 36.6 h | 4.8 h of measured cost goes; the gaps hold up to 13 h |

The first version of this page said "about 30% less". The reviewer's reading is 20% to 30%, and it is taken. The
first estimate left out four costs: the walk-brief reader stays (a steward did that work); the looks at the live game
are new work; a judge's preparation is paid again when two looks are more than an hour apart; a repaired check now
owes a look.

Three things that the measure says against the easy story:

- **One context does not mean fewer context reloads.** Today's runs already fill their contexts. The builder's work
  on that version would still be about 8 segments. What is saved is the cold read of the mod at each one, the
  boundary runs, the waits and the game loads.
- **A fork saves tokens, not seconds.** 44 s and 73 s from forks against 54 s cold. The speed of the loop comes from
  a look that starts in seconds instead of a tick, a settle wait and a cold run. That speed is not measured yet: no
  such loop has run.
- **One fork alone does not pay.** The prepared session costs 174k once. Two looks cost 25% less than two cold
  starts; the saving grows with each look that one prepared session serves within the hour.

## The fork measurement (one real case: the fresh read of one code fix, Opus)

| | seconds | tokens |
|---|---|---|
| the prepared judge session (once) | 20.5 | 174,433 |
| fork A, one judgement | 73.0 | 70,377 |
| fork B, one judgement | 43.6 | 65,142 |
| cold start, the same judgement | 53.9 | 208,003 |

Each fork read its 80,761-token preparation from the prompt cache and wrote 596 tokens. Fork B held nothing of fork
A. The prepared session was unchanged by its forks. All three verdicts agree. The reviewer recomputed each figure
from the raw readings: they hold.

## The other choices that the design took for you

The reviewer read each of the first nine against the evidence and called each one supported (the first one for a
fault of the mod only: your question 1).

1. **The refusing judge fixes a fault of the mod.** The builder answers its questions, and is its hands at the game.
2. **The loop has no count of rounds.** It stops when it goes in a circle (a fix breaks an earlier fix; the same
   fault comes back; two bars take turns), at the card's spend limit (your number), or at a real stop. Your counts
   of 2026-11-12 stay: the third refusal of one bar brings the neutral fixer and an alarm. Evidence: about four
   fixes in five pass their first fresh validation (measured on pipeline code: 16% to 25% report a second fault).
3. **The loop to a pass is for mods.** For pipeline code the rule "no third read, flag the file" stays.
4. **The context is reloaded at your 400,000.** A model from measured parts puts the cheapest point near 340,000;
   400,000 costs about 2.6% more (guess, ~60%).
5. **On your hold, a live run stops at its next turn.** Today's rule says a live run finishes; a run for a whole
   version is too long for that.
6. **Every look of a blind round is a fork of a preparation that saw no work**, the first look included. A judge
   works in a room, not in the builder's clone.
7. **A program completes a card.** No steward run confirms a reading that a program made.
8. **One writer of a file at a time.** While a judge fixes, the builder does not publish those files.
9. **A game is held only while the next act needs it.** A look takes no run slot of its own.
10. **A repaired check owes a look** (new with the merge).
11. **The program, not the builder, takes the pictures for a look at the live game** (new with the merge).
12. **A look at a picture counts on the build that it saw** (new with the merge).
13. **A fix that a judge has read gets no fresh-reader ticket** (new with the merge).

## What GPT said

It was asked blind first. Its own answer was this same shape. Then it read the design as a skeptic, and its points
with a concrete case were taken. Each point of GPT and of the blind reviewer, and what was done with it:
`reviews.md`.

## The build, in order (each ticket has a red test; none is started)

The order changed: after each ticket lands, the pipeline is whole for a mod that is live on it.

1. One builder run across the cards, with the stops that reach it (your hold, the spend limit, a kill, a stall).
2. The judge program with its room, the prepared session and the fork.
3. The judge loop and its stops.
4. The reload inside the unit; the game stays.
5. Spend is booked on the card.
6. The over-measure program reads looks and reloads.

Ticket 1 alone makes your ruling true for Gimme Some Slack 0.3.0, and safe. Each ticket also rewrites the rule texts
that it changes, so that no text keeps the old rule. The build waits for the Conductor's read of this merge.

## What is not known

How fast the loop is in practice. Whether a forked judge catches what a cold judge catches. How much a reload
loses. Whether a fork's read keeps the cache alive for the next one. How the game says which build it has loaded.
Whether a judge's session can go on as the fixer in a second folder. What it costs to calibrate each new kind of look.
