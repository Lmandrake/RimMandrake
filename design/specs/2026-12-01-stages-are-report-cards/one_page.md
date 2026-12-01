# One page: one run, report cards, and judges beside it

For Mandrake. The full design: `design.md` in this folder. Nothing here is built yet, except the fork measurement.
Figures say **measured** or **guess**. Tokens are weighted tokens.

## What you ruled, and what the design does with it

| your words (2026-12-01, about 12:08 to 12:30 AM PST) | the design |
|---|---|
| "Phases are report cards you can complete, not contracts to die and be reborn for every phase." | A stage is a card. A program reads whether it is complete. A complete card ends no run and starts none. |
| "shared builder context as far as it will go ... reloading context when needed" | One builder run holds a mod version from the locked bars to "ready for his walk": build, offline tests, in-game tests, repairs. At 400,000 tokens of context (your number) it saves its state, and a fresh session goes on inside the same unit. The clone and the game stay. |
| "summon the judge in a parallel space" | The run calls one program. The program builds what the judge gets, starts the judge in its own room, and returns the verdict. The builder writes no word of what the judge reads. |
| "Each judge that fails a mod also fixes it, then regenerates a new fresh judge." | The judge that refuses becomes the fixer, test first. It may then ask the builder. A new judge validates. The loop goes on until a judge passes. |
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
| cold game loads | one for each driver run (3); median 3.7 min each, staging UNMEASURED | one for each stay at a game; a C# fix still loads the game |
| the validation of one repair | a cold reader: 208k tokens, started by the tick | a fork: 65k to 70k tokens, started at once |
| tokens of the version | 23.3M | about 15M to 17M: **about 30% less** (guess, ~50%); 17% is the measured boundary runs |
| wall time of the version | 36.6 h | 4.8 h of measured cost goes; the gaps hold up to 13 h |

Three things that the measure says against the easy story:

- **One context does not mean fewer context reloads.** Today's runs already fill their contexts. The builder's work
  on that version would still be about 8 segments. What is saved is the cold read of the mod at each one, the
  boundary runs, the waits and the game loads.
- **A fork saves tokens, not seconds.** 44 s and 73 s from forks against 54 s cold. The speed of the loop comes from
  a look that starts in seconds instead of a tick, a settle wait and a cold run. That speed is not measured yet: no
  such loop has run.
- **One fork alone does not pay.** The prepared session costs 174k once. Two looks cost 25% less than two cold
  starts; the saving grows with each look that one prepared session serves.

## The fork measurement (one real case: the fresh read of one code fix, Opus)

| | seconds | tokens |
|---|---|---|
| the prepared judge session (once) | 20.5 | 174,433 |
| fork A, one judgement | 73.0 | 70,377 |
| fork B, one judgement | 43.6 | 65,142 |
| cold start, the same judgement | 53.9 | 208,003 |

Each fork read its 80,761-token preparation from the prompt cache and wrote 596 tokens. Fork B held nothing of fork
A. The prepared session was unchanged by its forks. All three verdicts agree.

## The choices that the design took for you

1. **The refusing judge makes the fix.** The builder answers its questions, and is its hands at the game. (Your card
   of 2026-11-15 said the holder fixes; your words of tonight say the judge does.)
2. **The loop has no count of rounds.** It stops when it goes in a circle (a fix breaks an earlier fix, or the same
   fault comes back), at the card's spend line (your number), or at a real stop. At the third refusal on one line
   item the Conductor gets a line; the loop goes on. Evidence: about four fixes in five pass their first fresh
   validation (measured on pipeline code: 16% to 25% report a second fault).
3. **The loop to a pass is for mods.** For pipeline code the rule "no third read, flag the file" stays.
4. **The context is reloaded at your 400,000.** A model from measured parts puts the cheapest point near 340,000;
   300,000 and 400,000 cost within 2% of it (guess, ~60%).
5. **On your hold, a live run stops at its next turn.** Today's rule says a live run finishes; a run for a whole
   version is too long for that.
6. **A program completes a card.** No steward run confirms a reading that a program made.
7. **A judge works in a room, not in the builder's clone.** The room holds the work and nothing that was written
   about the work.
8. **One writer of a file at a time.** While a judge fixes, the builder does not publish those files.
9. **A game is held only while the next act needs it.** A look takes no run slot of its own.

## What GPT said

It was asked blind first. Its own answer was this same shape: one builder session, judges behind a boundary that a
program controls, programs that record completion. Then it read the design as a skeptic. Its sharpest points, all
taken: two bars that cannot both hold make a circle that the first stop rule did not see; that rule also stopped a
loop that was finding three real faults on one bar; a judge that has read the work cannot become the prepared
session; a look can pass a build that the game has not loaded; the judges' spend had no card. Each point and what
was done with it: `reviews.md`.

## The build, in order (each ticket has a red test; none is started)

1. The judge program with its room, the prepared session and the fork.
2. A card completes by a program; a complete card ends no run.
3. The judge loop and its stops.
4. The reload inside the unit; the game stays.
5. The over-measure program reads looks and reloads.
6. The spend line, the trial and the void follow the card and the attempt.

Tickets 1 and 2 make your ruling true for Gimme Some Slack 0.3.0. The build waits for the blind review of the design.

## What is not known

How fast the loop is in practice. Whether a forked judge catches what a cold judge catches. How much a reload
loses. Whether a fork's read keeps the cache alive for the next one. How the game says which build it has loaded.
