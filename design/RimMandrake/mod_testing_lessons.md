# What we learned about testing mods in the game (2026-12-14)

Your questions of 2026-12-14, answered in your order. Most of it comes from LeaningScrub's first in-game visit. That
visit used one game and one Opus run for 26 hours, made 60 attempts to set its scenes up, and wrote no verdict. Each
point below says where the rule now lives, so the next run reads it before it starts.

The new skill is `D:\Luke\dev\RimMandrake\skills\live-acceptance-design\SKILL.md`. It covers how to design a live test
pass that is cheap to fail. The rules that hold outside RimWorld went into
`D:\Luke\dev\MandrakeWorkflows\skills\test-pilot-sitting\SKILL.md`.

## 1. What are the lessons?

- **Our own test apparatus fails far more often than the mod.** LeaningScrub's 60 attempts found 66 root faults. Only 2
  were in the mod: one 99-second game tick, and one save that wrote bad keys. The other 64 were in our scripts, our
  staging, our records or the machines. In October, an earlier overnight run found 1 mod fault in 12 findings.
- **One fault anywhere stopped everything.** All seven scenes shared one big save of 24 maps. One hurt pawn on one map
  held back all 80 checks. One code stamp covered every scene, so a fix to one scene made all seven out of date.
- **Random pawns were a fault source, not a test.** 12 of the 66 faults came from generated colonists, animals or maps.
  Examples: a colonist whose backstory forbids hauling, a teenager, an old gunshot wound, wild animals on side maps.
- **The mod's own dangers acted on the test setup between scenes.** Venom vines scratched the staged residents, and a
  sleeper woke. Even the single tick that the game runs after each load did it: 30 of 48 residents were scratched on
  each load until we held the dangers off over that tick.
- **Our own process moved under a running test.** The run's own record writes moved its copy of the code, and the
  judge then refused 4 scenes. A deploy shipped a test cache folder, and the judge refused 6 of 7 scenes. Another queue
  took the game during a 4-minute gap. Out-of-date record files blocked the gates.
- **Stopping at the first fault found one fault per attempt.** 40 attempts of 3 to 21 minutes each. Listing every
  fault in one pass found 6, 5 and 2 faults per pass.
- **Most of a full pass is loading.** A full pass took 1 to 2.5 hours. In one pass, 103 of its 136 minutes went to
  reloading the 115 MB save before each scene.

Where it holds: every mod with many scenes and dangers that act on their own. DirectSun, a small mod with no such
dangers, had a clean setup run in about an hour. Skill: `live-acceptance-design`, §The lessons.

## 2. What should never be done?

- Never test on random pawns, animals or map content that we did not fix, heal or clear first.
- Never let one scene's fault hold another scene's checks.
- Never rerun the whole range to test a fix to one scene.
- Never restart a long attempt for each single fault.
- Never write records from the copy of the code that a running test depends on.
- Never trust that a held setting survives a load or a map switch.
- Never use a guessed item name in a scene, or an item that our curated list cuts: the game drops it with no error.
- Never rerun checks only because a stamp changed, without first looking at what the game returned.
- Never send a judge to a scene whose setup has not run clean.

Skill: `live-acceptance-design`, §NEVER.

## 3. What should always be done?

In this order:

1. Run the fast offline checks before taking a game. This is your rule of 2026-12-13.
2. Make the scenes independent of one another. Each scene has its own maps and its own pawns, and a fault blocks only
   that scene.
3. Use a fixed set of test colonists, healed, with fixed gear, and clear the wild animals.
4. Hold the mod's dangers off between scenes, and turn them on only while a scene is read. Write the hold again after
   every load.
5. Rehearse the setup alone, with no judge, until it runs clean. To test one scene, rehearse only that scene.
6. List every fault in one pass, then fix them all at once, each with a test that fails first. This is also your rule
   of 2026-12-13.
7. Freeze our own process while a test runs: one hold on the game for the whole sequence, and no code moves in that
   copy.
8. After each attempt, write down its minutes, its faults by kind, and the verdicts it gave. Then apply the stop rule
   (§6).

Skill: `live-acceptance-design`, §ALWAYS.

## 4. Which cheap checks should be run?

These were timed today:

| check | time | what it catches |
|---|---|---|
| the offline setup check of a mod's scenes | 10 s (LeaningScrub), 6 s (DirectSun) | cut or misspelled items, bridge tools that do not exist, wrong arguments; it found 5 such faults on its first run |
| the check of the scripts' bridge calls | 0.1 s | calls the game refuses: FlowWorks once spent 13 live runs on them |
| the stamps behind the judge's scene list | 0.1 s | out-of-date stamps: 16 of 17 were out of date and stopped one attempt |
| the range's currency check | 22 s | an out-of-date setup save, before a visit is spent on it |
| one planted fault per new check | one extra scene run | a check that cannot fail: 5 FlowWorks checks computed their answer from fixed numbers |
| one screenshot before blaming a scene | seconds | a game that has stopped drawing |

Skill: `live-acceptance-design`, §Cheap checks.

## 5. Which checks are not worth their cost?

| check | cost | what it bought |
|---|---|---|
| a full rehearsal to test a fix to one scene | 1 to 2.5 hours | 51 of 66 faults lived in one scene each |
| stop-at-first-fault attempts | 40 attempts | one fault each |
| rerunning checks that a stamp voided | 1,047 reruns on Ignition | no verdict changed |
| a full rerun after a small fix to shared code during a visit | 30 Graffiti verdicts thrown away | nothing the fix needed |
| a guard job rerun when nothing it reads changed | 4 runs in 100 minutes, all the same | nothing new |
| a second look at a build already known to be flawed | one game | you stopped it on 2026-12-13 |
| a judge on a scene whose setup is not clean | one judge per scene | refusals of our staging, not of the mod |
| another game for every run | the machine's capacity | your word: "solving the symptom" |

Skill: `live-acceptance-design`, §Checks not worth their cost.

## 6. Which bad outcomes do we avoid, and how?

| outcome | how we avoid it |
|---|---|
| a day of attempts with no verdict | each scene is checked on its own; one bad map no longer holds the rest (landed today, not yet run in a game) |
| a scene spoiled by its own random pawns | fixed colonists, healed at setup, saved once and reused |
| the mod's dangers spoiling the setup | the dangers are held off between scenes and after every load |
| our own record writes moving the code under a test | records are written from a separate copy |
| another queue taking the game | one hold over the whole sequence; the queue now honours a kept game |
| fixes that never converge | the stop rule: when the same kind of fault comes back, fix the kind, not the case; after three attempts with no mod fault, stop and change the design of the test |

Skill: `live-acceptance-design`, §Bad outcomes and §The stop rule.

## Machinery that still lets this happen

The rules alone cannot prevent these. None was fixed in this run.

- **The per-scene check, the one-scene rehearsal and the saved colonists have never run in a game.** They landed this
  morning. Known fix: run them once on LeaningScrub, and time the one-scene rehearsal.
- **Nothing stops a run from writing records from the copy of the code that its test depends on.** The LeaningScrub
  run worked around this by hand. Known fix: the record tools refuse in a copy that holds a running rehearsal or visit,
  or write from a separate copy on their own.
- **The fresh code reader commits its repair into the copy that started it.** A reader started during a rehearsal
  made that rehearsal out of date. Known fix: the reader works in its own copy.
- **The builder's instructions say to publish the rehearsal summary after each rehearsal.** That publish moves the
  copy, which can put the rehearsal that the visit needs out of date. Known fix: publish the summary from a separate
  copy.
- **The game puts every held setting back whenever a load or a map switch ends the bridge session.** The range now
  writes the hold again at each known point, but any new step that loads or switches maps must remember to do the same.
  Known fix: a hold that the bridge itself keeps across loads. Not designed yet.
- **Every scene read reloads one large save.** Known fix: a separate, smaller save for each scene. The study measured
  this but did not build it.
- **No program groups the faults by kind across attempts, or applies the stop rule.** Each rehearsal lists its faults
  with their class, but whether attempts converge is judged by hand. Known fix: the rehearsal record also names each
  fault's kind, and a check reads the last attempts and says "converging" or "not converging". A stop rule should be a
  script, not a request.
- **SteveDesktop cannot run some offline tests.** Three LeaningScrub tests need a source tree that exists only on
  Archmagi. Its .NET also needs a special setting before it builds. So those tests fail there for the machine, not the
  mod. Known fix: such a test reports that it could not look, instead of a failure.
- **The cleanup after a failed attempt can raise a second error that hides the first.** The rule says to read the
  first fault in the record, but the error printed last is still the cleanup's. Known fix: the rehearsal prints its
  first fault last. Not built.
