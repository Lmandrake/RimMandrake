# The problem, as sent to the outside reviewer before any design of ours (blind step)

You are asked for your own design. No design of ours is attached. Use no tools; answer from this text.

## The system today

A software factory builds game mods (RimWorld) with LLM coding agents (headless Claude Code sessions). The unit of
work is one versioned mod. A mod version passes these stages:

1. Designer: the bars (plain sentences about what the player sees) are written and locked.
2. Preflight: a program checks the build spec. No model.
3. Offline build: a builder agent writes the code and each bar's check (seen failing first), and runs the offline tests.
4. (4 and 5, one stage) Blind offline challenge: a fresh judge agent that did not build the mod first writes its own
   tests from the bars alone, then reviews the code and plants faults. A judge that finds a fault fixes it, test
   first; one fresh reader that did not make the fix validates the fix. One round per version.
5. (6) In-game acceptance: a live-driver agent deploys the mod to a running game, stages scenes, and scripts give the
   verdict on each in-game check.
6. (7) Walk brief: one fresh reader writes a brief for the owner. It judges nothing.
7. (8) The owner walks the mod in the game and passes it or names Problems.

A timer tick (every 60 s, a program, no model) decides what to launch. Today each stage has its own agent run: when a
stage's exit is met, the run ends, a "steward" agent run confirms the exit and moves the stage, and the tick starts a
new run for the next stage. The new run starts cold: it reads the mod again, loads the game again and stages again.

## What it costs today (measured on the last three mod versions)

- Every automatic stage move ended one run and started another. In two versions no run crossed a stage.
- Version A: 16 runs, of which 7 were steward runs at stage boundaries (2.7 h wall, 4.0M weighted tokens of 25.5M).
  Version B: 10 runs, 4 at boundaries (5.5 h, 3.0M of 28.8M). Version C: 104 runs, 23 at boundaries (15.7 h, 19.9M of
  254M).
- The gap from the end of one work run to the start of the next at a stage move: 23 to 412 minutes (these gaps also
  contain holds and waits for a slot).
- A fresh agent run in this repo spends a median of 414k weighted tokens before its first new act (measured on 16
  runs). A resume of the same session within the 1 hour prompt-cache life spends a median of 320k; a resume after the
  cache died spends 869k. Each request of a session reads its whole context from the cache at 0.05 weighted per token,
  so a 400k context costs 20k per request to carry. A cache write costs 2 per token. Output costs 5 per token.
- A cold game deploy and load takes 1.5 to 12 minutes (median 3.7); the staging of scenes comes on top.
- A measured fork: one judge session was prepared (it read its role and rules, not the work): 20 s, 174k weighted.
  Two forks of it (`--resume <id> --fork-session`) each judged one small real code fix: 44 s and 73 s, 65k and 70k
  weighted; each fork's first request read the 81k-token preparation from the prompt cache and wrote 596 tokens; the
  second fork held nothing of the first; the prepared session's transcript was unchanged by its forks. The same
  judgement from a cold start: 54 s, 208k weighted.

## What the owner ruled (the outcome he wants)

- "Phases are report cards you can complete, not contracts to die and be reborn for every phase. That's needless
  ceremony rather than rigor." No more sleeping and waking of mod phases.
- One builder context goes as far as it can: build, offline tests, in-game tests, repairs; the context is reloaded
  only when needed.
- A judge is summoned "in a parallel space" when one is owed: a separate context, started at once, beside the live
  game where the work is in the game, with no reload of the game.
- "Each judge that fails a mod also fixes it, then regenerates a new fresh judge." The new judge may be the same
  judge "rewound" to the moment before it looked at the work. The loop repeats until the work is right, "without ever
  getting rid of blind review". Then the mod is ready for his walk.
- A refusing judge may, after its decision, ask the builder questions, find the fix and make it. A new judge checks
  the result. The one condition: the new judge has no exchange with the builder before its decision.
- Delta evidence only: after a change, only the checks that the change touches run again. Nothing already known is
  measured or judged again. A program, not a hand, finds a run that measures more than its change touches.
- His walk stays his. Four other acts stay his (a live flight test, a replacement of art he kept, a money spend,
  publication).

## Constraints that stand

- No builder judges its own work. No judge sees the builder's reasoning before its decision. A fix is validated by a
  judge that did not make it.
- Several games exist; one agent drives one game at a time; a game lock belongs to a process and is free when the
  process ends.
- An account can run out; the owner can put a hold on a mod or stop the pipeline; these are real stops.
- A limit (a count, a timeout, a cap) must name the danger that it guards and the evidence that the danger happens;
  otherwise there is no limit. One earlier incident: a judge loop refused 9 times overnight and spent 90M tokens.
- A killed or timed-out run spends no "trial".
- A context window is finite; a large context costs tokens on every request.

## What we ask of you

1. Give two or three genuinely different designs that reach the owner's outcome (not one design at three sizes). For
   each: how it works, what it costs to build and to run, where it fails, and when it is the best choice.
2. Give your pick, and what would change your mind.
3. Say how the judge loop should end when it does not converge. If you name a count, name the danger and the evidence
   you would want for it.
4. A forked judge must stay blind. Name each way that the work, or the reasoning of the builder or of an earlier
   fixer, can reach a judge that is forked from a prepared session, and what closes each way.
5. Name the three things that you would measure first, because the design depends on them.
