# What we learned about testing mods in the game (2026-12-14)

Your questions of 2026-12-14, answered in your order, with your two rulings of the same morning applied. Most of it
comes from LeaningScrub's first in-game visit. That visit used one game and one Opus run for 26 hours, made 60 attempts
to set its scenes up, and wrote no verdict. Each point below says where the rule now lives, so the next run reads it
before it starts.

The skill is `D:\Luke\dev\RimMandrake\skills\live-acceptance-design\SKILL.md`. It covers how to run a live test pass
whose faults are seen, explained and fixed fast. The rules that hold outside RimWorld went into
`D:\Luke\dev\MandrakeWorkflows\skills\test-pilot-sitting\SKILL.md`.

**What your rulings changed.** The scenes share one range, one save and its maps because you asked for efficient use of
the game. That stays, and the verdict still comes from the whole shared range. The first version of this page blamed
the sharing ("one fault anywhere stopped everything") and made separate scenes a goal. That text is deleted. The real
fault was how slowly each fault was seen, explained and fixed. Part 1 measures that.

## 1. What are the lessons?

**How slow it was.** For each of 64 faults, I timed three spans from the visit's run folders and its driver's 561
messages: from the start of the attempt to the fault being seen, from seen to the cause known, and from the cause known
to a run on the game proving the fix.

| how the attempts ran | faults | seen (typical, worst) | cause known (typical, worst) | fix proven (typical, worst) |
|---|---|---|---|---|
| each attempt stopped at its first fault (2026-12-13, 02:57 to 17:49) | 43 | 7 min, 21 min | 1 min, 113 min | 10 min, 440 min |
| each pass listed every fault (18:33 to 08:15 the next morning) | 21 | 68 min, 154 min | 10.5 min, 133 min | 224 min, 295 min |

Times are Pacific. "Typical" is the median. 2 causes were never named at the time, and 14 fixes were not yet proven or could not be timed.

- **Overnight, each fault was quick, but they came one at a time.** The first 34 faults took 7 hours.
- **Later, faults were seen late, explained late and proven much later.** Each pass that listed every fault found 1 to 7.
  - **Seen late:** a pass printed almost nothing while it ran, and each fault's reason came only with the record at its
    end, 64 to 153 minutes after the start. The driver wrote "the rehearsal prints nothing while it stages, which is
    normal" after 74 minutes. Twice a whole scene failed and its reason arrived 81 and 97 minutes later, with the
    record.
  - **Explained late:** the reading that names the cause was not taken when the fault happened. A downed-pawn refusal
    did not name the pawn, and its cause (a frail generated resident) was found 13 hours later. Nothing recorded which
    event put the held venom setting back, so five attempts over 14 hours found the places one at a time.
    Twice the driver read a finished attempt only after another long wait (56 and 113 minutes).
  - **Proven late:** for most fixes the only proof was the next full pass, after publish, deploy, gate records and fresh
    reads: 185 to 440 minutes. The two fixes proven by a direct test of the fault on the game took 10 minutes each.
- **Our own test apparatus fails far more often than the mod.** 66 root faults in 60 attempts; only 2 in the mod (a
  99-second game tick and a save that wrote bad keys). In October an earlier live test found 1 mod fault in 12 findings.
- **Random pawns were a fault source, not a test.** 12 of 66 faults came from generated colonists, animals or maps.
- **The mod's own dangers acted on the test setup between scenes.** Venom vines scratched staged residents; even the
  single tick the game runs after each load scratched 30 of 48 residents until we held the danger off over that tick.
- **Our own process moved under a running test.** Record writes moved the run's copy of the code (4 scenes refused); a
  deploy shipped a test cache folder (6 of 7 refused); another queue took the game in a 4-minute gap.
- **Listing every fault in one pass beats stopping at the first.** It found 6, 7, 2, at least 4, 2 and 1 faults per pass.
  A pass that can no longer give a verdict should still go on listing faults: two passes found 6 more and 1 more after
  their first failed scene.

Where it holds: every mod with many scenes and dangers that act on their own. DirectSun, a small mod with no such
dangers, had a clean setup run in about an hour. Skill: §The lessons, §Fast to see, §Fast to explain, §Fast to fix; the
fault-by-fault table is in `D:\Luke\dev\RimMandrake\skills\live-acceptance-design\references\history.md`.

## 2. What should never be done?

- Never test on random pawns, animals or map content that we did not fix, heal or clear first.
- Never wait for the end of a pass to learn why a fault you have already seen happened.
- Never let a refusal drop the reading that names its cause.
- Never wait for the next full pass to learn whether a fix works: test the fault itself on the game first.
- Never guess the same piece of game behaviour twice: after one wrong guess, ask you.
- Never restart a long attempt for each single fault.
- Never write records from the copy of the code that a running test depends on.
- Never trust that a held setting survives a load or a map switch.
- Never use a guessed item name in a scene, or an item that our curated list cuts: the game drops it with no error.
- Never rerun checks only because a stamp changed, without first looking at what the game returned.
- Never send a judge to a setup that has not run clean.

Skill: §NEVER.

## 3. What should always be done?

In this order:

1. Run the fast offline checks before taking a game. This is your rule of 2026-12-13.
2. Use a fixed set of test colonists, healed, with fixed gear, and clear the wild animals.
3. Hold the mod's dangers off between scenes, and turn them on only while a scene is read. Write the hold again after
   every load.
4. Rehearse the setup with no judge. One pass lists every fault, and prints each fault with its reason the moment it
   happens.
5. Take the reading that names the cause at the fault: what hurt the pawn, what put the setting back, the refusal's own
   text.
6. Prove each fix on the game first, by a direct test of the fault (10 minutes, twice) or by setting up only its scene
   (not yet timed), then fix all the faults of the pass at once, each with a test that fails
   first. This is also your rule of 2026-12-13. The next whole pass gives the verdict.
7. Ask you when the cause is how the game behaves and our first explanation failed (part 7), and go on meanwhile.
8. Freeze our own process while a test runs: one hold on the game for the whole sequence, and no code moves in that
   copy.
9. Write one line per fault: its kind and its four clock times (start, seen, cause known, fix proven). Then apply the
   stop rule (part 6).

Skill: §ALWAYS.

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

Skill: §Cheap checks.

## 5. Which checks are not worth their cost?

| check | cost | what it bought |
|---|---|---|
| the next whole pass as the only proof of a fix | 3 to 7 hours from cause to proof | a proof that a 10-minute test of the fault would have given |
| stop-at-first-fault attempts | 40 attempts | one fault each |
| waiting for the record to explain a fault already seen | 81 and 97 minutes | nothing the fault's own line could not have said |
| rerunning checks that a stamp voided | 1,047 reruns on Ignition | no verdict changed |
| a full rerun after a small fix to shared code during a visit | 30 Graffiti verdicts thrown away | nothing the fix needed |
| a guard job rerun when nothing it reads changed | 4 runs in 100 minutes, all the same | nothing new |
| a second look at a build already known to be flawed | one game | you stopped it on 2026-12-13 |
| a judge on a setup that is not clean | one judge per scene | refusals of our staging, not of the mod |
| another game for every run | the machine's capacity | your word: "solving the symptom" |

Skill: §Checks not worth their cost.

## 6. Which bad outcomes do we avoid, and how?

| outcome | how we avoid it |
|---|---|
| a day of attempts with no verdict | each fault printed with its reason as it happens; the cause reading taken at the fault; each fix proven by a direct test in minutes; you asked about game behaviour |
| a scene spoiled by its own random pawns | fixed colonists, healed at setup, saved once and reused (the saved set has not yet run in a game) |
| the mod's dangers spoiling the setup | the dangers are held off between scenes and after every load |
| our own record writes moving the code under a test | records are written from a separate copy |
| another queue taking the game | one hold over the whole sequence; the queue's worker was changed to honour a kept game (tested offline, not yet seen in a game) |
| fixes that never converge | the stop rule: when the same kind of fault comes back, fix the kind, not the case, and ask you what else of that kind there is; after three attempts with no mod fault, stop and change how the test is run |

Skill: §Bad outcomes and §The stop rule.

## 7. When should a stuck live test call you in, and with what?

**Where one question to you would have saved attempts:**

| attempts | the question | what it would have saved |
|---|---|---|
| a generated colonist could not haul (attempt 11), then plants, teenagers, old animals, hunting, an unhealthy pawn | "What about a generated colonist or animal can differ in a way that stops a staged job?" | 7 attempts (about 80 minutes) and two faults of a later 76-minute pass; our fixed colonists covered backstory, age and traits but not old wounds and chronic conditions |
| a colonist refused to sow a reachable cell (attempts 17 to 19) | "Why would a colonist refuse to sow a cell beside a tree?" | 2 attempts and two wrong guesses |
| a killed pawn's knife went missing (attempts 23 to 25) | "When a pawn dies, where does its weapon go?" | 2 attempts and one wrong guess |
| power armor was never worn, then the replacement rifle's name did not exist (attempts 41 to 42) | "Which armor and guns does our curated list cut, and what does vanilla call its rifle?" | 1 attempt |
| wild animals on generated maps (attempts 9 and 49) | "What does a generated map bring that acts by itself?" | probably one fault of a later pass |

The venom setting lost at every load (5 attempts over 14 hours) came from engine and bridge internals; I cannot say
whether a question would have helped there.

**The trigger, now a rule in the skill.** The run asks you when:

- the cause of a fault is how the game behaves (vanilla, an expansion, another mod, our curated lists, or what the mod
  is meant to do), not our code, and our first explanation failed: one wrong guess, or the same fault again;
- a kind of fault comes back after its fix: "what else of this kind is there?";
- three attempts in a row found no fault in the mod.

**The question holds** what we saw with its evidence, one picture or one reading, two or three options in plain words
with our recommendation, and what the run will do if you do not answer. The run posts it as a note on its item, and
the Conductor brings it to you as a card.

**The run goes on while it waits.** It acts on its default at once, works the other faults, and reads your answer
before its next attempt.

Skill: §Call in a person who knows the game.

## Machinery that still lets this happen

The rules alone cannot prevent these. None was fixed in this run: the running LeaningScrub visit holds the range code,
and a change to it would make that visit's current rehearsal out of date.

- **The standing rule on asks kept the runs from asking you.** `design/RimMandrake/delegation_policy.md` §1
  (Evidence-for-Ask, and `CLAUDE.md` §Stops that the work did not cause) makes a mod-or-harness call one that agents
  decide alone, and says to take the obvious answer instead of pausing. The runs read a question as a pause and their
  own guess as the obvious answer. The same rule allows a question that carries "concrete evidence ... that the user's
  knowledge would give a much better answer". A failed explanation of game behaviour (a wrong guess, a fault that comes
  back) is that evidence, and the question is not a pause because the run goes on. The skill now says so. Known fix:
  the rule itself names game knowledge as evidence and says that a question does not stop the run. That is a change to
  the delegation policy, for the Conductor to decide.
- **No program brings a run's question to you.** A `QUESTION FOR HIM:` note reaches you only if the Conductor reads it.
  Known fix: the Conductor's status view lists open `QUESTION FOR HIM:` notes.
- **A pass printed almost nothing until its record at the end** (to 2026-12-15). Built: the range code prints each step
  and each fault with its reason as it happens, and the bridge client prints each failed call and writes one telemetry
  record per scene run (`design/specs/2026-12-15-scene-telemetry/boundary.md`).
- **A refusal does not carry the whole reading that names its cause.** Built on 2026-12-15: each range fault carries the
  census at the fault and the scene's own failure text (`scene_range.cause_reading`). Still open: the census names a
  downed pawn but not its hediffs, and nothing logs which event put a held setting back. Known fix: the bridge logs
  every settings revert with its cause.
- **The one-scene setup and the saved colonists have never run in a game.** They landed this morning. They are the
  fast repair tools of part 3, step 6. Known fix: run them once on LeaningScrub, and time the one-scene setup.
- **Nothing stops a run from writing records from the copy of the code that its test depends on.** The LeaningScrub
  run worked around this by hand. Known fix: the record tools refuse in a copy that holds a running rehearsal or visit,
  or write from a separate copy on their own.
- **The fresh code reader commits its repair into the copy that started it.** A reader started during a rehearsal
  made that rehearsal out of date. Known fix: the reader works in its own copy.
- **The builder's instructions say to publish the rehearsal summary after each rehearsal.** That publish moves the
  copy, which can put the rehearsal that the visit needs out of date. Known fix: publish the summary from a separate
  copy.
- **The bridge puts every held setting back whenever a load or a map switch ends its session.** The range now
  writes the hold again at each known point, but any new step that loads or switches maps must remember to do the same.
  Known fix: a hold that the bridge itself keeps across loads. Not designed yet.
- **No program records the three times or applies the stop rule.** Whether attempts converge is judged by hand. Known
  fix: the rehearsal record names each fault's kind and its clock times, and a check reads the last attempts and says
  "converging" or "not converging". A stop rule should be a script, not a request.
- **SteveDesktop cannot run some offline tests.** Three LeaningScrub tests need a source tree that exists only on
  Archmagi. So those tests fail there for the machine, not the mod. Known fix: such a test reports that it could not
  look, instead of a failure.
- **The cleanup after a failed attempt can raise a second error that hides the first.** Known fix: the rehearsal
  prints its first fault last. Not built.
