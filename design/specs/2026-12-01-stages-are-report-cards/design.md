# One run, report cards, and judges beside it: the improved Maturation Pipeline as one design

**Design Version 0.1.0 of this change to the pipeline. A design for Mandrake to read and argue with. Nothing in
"The build" is built. Merged once with the blind review (`blind_review.md`) on 2026-12-01; `reviews.md` says what
changed for each finding.** Item `RIMMANDRAKE_MAKE_STAGES_REPORT_CARDS_ONE_RUN_COMPLETES_NO_REBIRTH`. Written
2026-12-01 by a detached BENCH run (Fable 5.2).

Beside this page: `one_page.md` (the summary), `boundary.md` (what the machinery accepts and promises, with the name
of each test), `01-three-ways.md` (three other ways and why this one), `reviews.md` (what the outside reviewer said and
what was done with each point), `review_brief.md` and `blind_review.md` (the blind review and its brief), `fork_measure.py` and
`fork_readings.json` (the fork measurement).

Every figure says **measured** or **guess** with a confidence. Tokens are weighted tokens (`weighted_v2`).

Words used here:

- **Card**: one stage of the Maturation Pipeline, read as a report card. A program reads whether the card is complete.
- **The builder run**: the one run that holds a mod version from its first build card to "ready for his walk".
- **Segment**: one session of the builder run. A context reload ends a segment and starts the next one.
- **Judge**: a context that did not make the work and decides on it. A fresh reader, a blind judge, an art judge and
  the judge beside the live game are all judges.
- **Look**: one judgement by one judge on a named scope.
- **Prepared judge session**: a judge session that has read its brief, the bars, the rules and the references, and
  has not seen the work.
- **Fork**: a new session that starts as a copy of a prepared judge session (`claude --resume <id> --fork-session`).
- **Room**: the folder where a judge works. It is not the builder's clone.
- **Line item**: one bar with the one check that decides it (the word of the Maturation Pipeline spec).

---

## 1. His words

All typed to the Conductor. Each one is on the ledger as an OWNER note, word for word.

**About 12:08 AM PST 2026-12-01** (item `RIMMANDRAKE_SEAT_FRESH_JUDGE_BESIDE_LIVE_GAME_BUILDER_REACTS_LIVE`):

> You know you can start a fresh reader judge instantly beneath an otherwise live game right away. In the very same
> game. No loss of game context. You can even have the builder stay with the game while the judge judges and then
> react live to his guidance. Is this ever done?

**About 12:12 AM PST 2026-12-01** (the same item):

> Precisely. Not only does the instant judge appear without reload, but if he finds something he does not like, he can
> then ask questions and deduce a fix and fix it right there. Then a new judge could even be summoned again to check
> that it all looks good. That's perfectly valid so long as the new judge doesn't consort with the builder until after
> his decision. This seems like a way faster way to go.

**12:16 AM PST 2026-12-01** (this item):

> We previously ruled that it was acceptable to go from offline tests to online tests using the same context and
> builder. This just continues that: summon the judge in a parallel space. No more sleeping and waking of mod phases.
> Phases are report cards you can complete, not contracts to die and be reborn for every phase. That's needless
> ceremony rather than rigor.

**About 12:19 AM PST 2026-12-01** (this item):

> One could just keep going on this. Each judge that fails a mod also fixes it, then regenerates a new fresh judge. One
> might even imagine asking the judge to simply rewind their conversation to a previous time earlier just before
> checking the mod. Then proceeding anew without even needing to reload all the context and spin up a new Claude
> session. If still not good, fix it and spin up another again. This can continue quite quickly until it's gotten
> right without ever getting rid of blind review. I think this is really important and could massively accelerate our
> pipeline.

**About 12:30 AM PST 2026-12-01** (this item, his order for this document):

> Please spend some fable time fleshing out this improved pipeline concept all folding together: shared builder
> context as far as it will go from build all the way to offline and online tests, reloading context when needed.
> Then, instant judges as needed that either pass you or become fixers and then transform into fresh blind judges and
> so on until you're ready for a human walk. Document up that whole wave of improvements we've dreamed up and have it
> deeply reviewed. Also, have gpt look it over as well

**About 10:47 PM PST 2026-11-30** (item `RIMMANDRAKE_OPEN_SLACK_ZERO_THREE_SMALL_INCREMENT_HE_SAID_NOW`):

> Please ensure we are ONLY grabbing images from art changes rather than validating whole bars, and only about things
> that actually changed, correct? DELTA passing evidence gathering only. Don't burn my tokens on things we already
> knew. I mean it. Monitor!

**About 10:54 PM PST 2026-11-30** (item `RIMMANDRAKE_FLAG_OVER_MEASURING_RUNS_BY_PROGRAM_NOT_BY_HAND`):

> If the pipeline goes hog-wild and over-measures and over-proves, file fix-the-form tickets immediately to stop this
> kind of behavior. We shouldn't have to do this by hand. It should be automatic.

---

## 2. The design in ten lines

1. A stage is a card. A program reads whether a card is complete. A complete card ends no run and starts no run.
2. One builder run holds a mod version from the locked bars to "ready for his walk": it builds, tests offline, takes
   a free game, tests in the game and repairs, in one context.
3. The builder run writes down what it learns as it goes. When its context is large, a fresh session of the same run
   goes on from those records, inside the same unit. The clone and the game stay where they are.
4. When a card owes a judge, the run calls one program. The program builds what the judge is given, starts the judge
   in its own room, and returns the verdict. The builder writes no word of what the judge reads. Each verdict names
   the exact build that it judged.
5. A judge passes the work or refuses it. A judge that refuses a fault of the mod then becomes the fixer: it may ask
   the builder, and it makes the fix, test first. A fault of the criterion (the bar's words, its check or its scene)
   goes to the neutral fixer, as he ruled on 2026-11-12.
6. A new judge then validates the result. The new judge is a fork of a prepared judge session: it holds its brief
   and rules, and nothing of the work, of the earlier judge or of the fix. The loop repeats until a judge passes. It
   stops without a pass only when it goes in a circle: a fix breaks an earlier fix, or the same fault comes back.
7. After any change, only the checks and the looks that the change touches run again. No look goes back to a bar that
   an earlier walk passed and nothing touched. A program flags a run or a look that does more, and files the fix.
8. The run stops only for a real reason: his hold, a `pipe off`, the account line, the spend line of a card, a system
   failure, or nothing left but his acts. A full context, a complete card and a judge at work are not stops.
9. The tick reads cards. It starts a run only for a mod that has none, and a judge only when a card owes one and no
   run asked for it.
10. His walk stays his. His other four acts stay his. Blind review stays: no builder judges its own work, and no
    judge has an exchange with the builder before its decision.

---

## 3. The flow of one mod version

### Today (measured)

```
 lock ─▶ preflight ─▶ BUILDER RUN ──dies──▶ steward run ──▶ JUDGE RUN ──dies──▶ steward run ──▶ DRIVER RUN ──dies──▶
         (program)    reads the mod cold      confirms,       reads the mod       confirms,       reads the mod cold,
                      builds, tests           moves the       cold, challenges,   moves the       loads the game cold,
                                              stage           fixes               stage           stages, tests
   ──▶ steward run ──▶ (a failed line: FIXER RUN, cold) ──▶ DRIVER RUN again (cold game load) ──▶ steward run
   ──▶ walk-brief run ──▶ HIS WALK
   between every two boxes: the run ends, the tick waits 180 s, the tick (60 s) launches, a slot is found
```

### In this design

```
 lock ─▶ preflight ─▶ ┌──────────────────────── ONE BUILDER RUN ────────────────────────────────────┐ ─▶ HIS WALK
         (program)    │ build ─ offline tests ─ take a free game ─ in-game tests ─ repairs ─ ...     │
                      │   (context large? save state; a fresh session goes on in the same unit;      │
                      │    the clone and the game stay)                                               │
                      └──────┬───────────────────┬──────────────────────┬───────────────────┬────────┘
                             │ a card owes       │                      │                   │
                             ▼ a judge           ▼                      ▼                   ▼
                        blind round         look at the           fresh read of        walk-brief
                        (judge, own room)   live game (judge,     a code fix           reader
                             │              own room, same game)       │
                    refuses? ▼                                         ▼
                    the judge fixes, test first ──▶ a FORK of the prepared judge validates ──▶ pass, or again
   cards: Offline build ✔   Blind challenge ✔   In-game acceptance ✔   Walk brief ✔   (a program reads each one)
```

The cards keep his stage names and numbers: Preflight (2), Offline build (3), Blind challenge (4 and 5), In-game
acceptance (6), Walk brief (7), His walk (8). The Designer (1) comes before the builder run and does not change here.

---

## 4. The builder run

### What it does

The builder run does the work of today's builder, live driver, road-back fixer and steward for one mod version:

- It builds each bar and writes each bar's check, seen failing first (the Offline build card).
- It runs the offline tests.
- When a bar has an in-game check, it takes a free game by name, deploys the mod's small list and runs the in-game
  checks that its change touches (the In-game acceptance card). This is already the rule of the builder role
  (`src/RimMandrake/rimflow/roles/builder.md`, "The live pass").
- When a check fails, it classes the failure (the mod is wrong, the check is wrong, the scene is wrong) and repairs
  it where it stands. A repaired check counts only when it is seen to fail on a planted fault and pass on the real
  build. That rule does not change. One thing is added. Today a separate driver run makes that classing. Here the
  builder made the mod, so a builder that calls its own check wrong is a judge of its own work. So a check or a scene
  that the builder repaired owes a look: a fork reads the repaired check with its two readings, and the card's exit
  does not count the row before that look passes (§5).
- When a card owes a judge, it calls for one (the judges, below) and goes on with other work where that is safe.
- It ends when every card before his walk is complete, or at a real stop.

The order of the work follows the conditions, not the stage numbers. The in-game check of bar 1 can run before bar 2
is built. The blind round can run while the builder is at the game. The walk brief waits for the other cards.

### What it keeps in its context, and what it writes down

The run keeps in its context what no record keeps well: the exact text that it read, the errors of its failed
attempts, the theories that it ruled out, and where it looked and found nothing (measured as the loss of a fresh
start in `design/specs/2026-11-25-sleep-and-resume/findings.md`).

The run writes down, as it goes, what a fresh session needs to go on with no loss of decided things:

| what | where | when |
|---|---|---|
| each test and each in-game run, with the build that it ran on | the mod's test table and rows (`maturation.py live-row`), the mod ledger (`test.run`, `live.run`) | at each run of a check |
| each cause that it tried or ruled out | the mod ledger (`cause.tried`, `cause.refuted`) | at each experiment |
| its progress: theory, experiment, reading, next act | a `PROGRESS:` note on its item | after each step that changes what it knows |
| the state of the game that it holds: the game's name, the deployed build, the staged scene and its save | the mod ledger (`session.checkpoint`) | after each staging |
| what the next segment must read first, by path | the run's state file | before a reload |

All of these exist today except the game state in the checkpoint. The rule for the run: **a thing that is only in
your context is not yet known to the pipeline.**

### When the context is reloaded, and how

- **When.** At the first natural boundary after the context passes the holder ceiling, 400,000 tokens (his card of
  2026-11-15, "Try 400k first"; `holder_context_ceiling_tokens`). A natural boundary is a published fix, a recorded
  check run, or a complete card. A model from measured parts says that the cheapest reload point is flat between
  300,000 and 400,000 tokens of context (guess, ~60%). The parts: a fresh segment reaches its first new act with
  about 135,000 tokens of context (measured median); each request adds about 3,500 tokens (measured: 2.07M over 592
  requests) and reads the whole context at 0.05 weighted per token; a reload costs about 300,000 weighted (guess).
  The cheapest ceiling by that model is about 340,000; 300,000 costs 1.8% more and 400,000 costs 2.6% more (the blind
  reviewer's recomputation). So his number stands.
  It is not proven best: the cost of a reload is the guessed part.
- **How.** The run writes its state file and its progress note and ends its session. The unit does not end. The unit
  starts a fresh session of the same role from the packet, the state file and the notes. The clone, the game lock, the
  deployed build and the staged scene are the unit's, not the session's, so they stay.
- **What it costs.** A reload is a fresh start of the context: the first request of a fresh run here writes a median
  of 121,000 to 213,000 weighted tokens (measured, work and driver runs of Gimme Some Slack 0.2.0). The run then reads
  again only the files that its next act needs.
- **What a reload is not.** A reload spends no trial. It re-measures nothing: the rows that the last segment recorded
  stand. It loads no game.
- **The first act of a new segment is to reconcile.** A record can be older than the thing that it describes. The
  new segment reads the clone (what is committed, what is not), and at a game it reads the live game: the build that
  is loaded and the state of the staged scene. Where the game differs from the checkpoint, it stages again from the
  scene's save. It does not act on the checkpoint alone.
- **A cause record names the build that it was found on.** "Ruled out" was true for one build. The packet marks each
  cause record whose files changed since its build as "found on an older build: check before you trust it".
- **A wait.** While the run waits for a judge or for a free game, it waits inside a foreground command and wakes at
  least once in 50 minutes, so that its context stays in the prompt cache (cache life 1 hour, measured; warm up to
  57 minutes, measured). The run ends for a wait only when the wait is one of the real stops of §8.
- **A game is held only while the next act needs it.** A run that turns to offline work for longer than a look saves
  its scene and releases the game, so that another mod can take it. A run that waits holds no run slot against a
  judge: a look rides on the slot of the run that asked for it. Otherwise four builder runs that each wait for a
  judge would fill the four slots, and no judge could start. The program that takes a card mark also reads the game
  lock: a run that marks a card with no game work while it holds a game is told to save the scene and release the game.
- **What the run slot guards, and why a look does not bring that danger back.** The count of run slots (`max_live`)
  guards the load of the machine: a load average of 50 on 14 cores, with ten runs live, made false timing reds on
  2026-11-23. A look beside a run that waits adds no working process. A look beside a run that goes on adds one. So the
  program starts a look only while the machine's load is under its line (`machine_load_per_core`, the line that
  `./publish` reads) and waits for the line otherwise. A look that the tick starts for a mod with no live run takes
  that mod's own free slot.

---

## 5. Judges beside the run

### Which cards owe a judge

| look | owed when | who it is today |
|---|---|---|
| the blind round of a version | the offline checks of every bar in the round's scope are green | the blind judge of Stages 4 and 5 |
| the fresh read of a code fix | a run fixed code (a mod fix in a sitting, a pipeline fix) | the fresh reader (`fresh_reader.py`) |
| the look at the live game | the run holds a game with its scene staged, and a bar about what the player sees is new, changed or touched | a written step of the builder role since 2026-12-01 (`roles/builder.md`, "The fresh judge beside the game"; `standing_rulings.md` §A fresh judge beside the live game) |
| the look at a repaired check or scene | the builder repaired a check or a scene of its own mod | new: today the repair counts on its two readings alone |
| the art judge | an art change has pictures to look at | the judge of `design/RimMandrake/art_judge_brief.md` |
| the walk-brief reader | every other card before his walk is complete | the Stage 7 reader (it judges nothing; it has no veto) |
| the examiner and the coverage judge | inside the Designer, before the lock | unchanged; each is a judge beside the Designer's run |

Each one is a separate fresh context, and each one stays separate for the same reason: the judge must not hold the
reasoning of the one who made the work. None of them is a new life of the builder run. The builder run does not end
to make room for a judge.

**A look is owed only for the delta.** His words of 10:47 PM PST 2026-11-30 bind every kind of look: "only about
things that actually changed". A look is owed for a line item only when the line item is new or changed in this
version (`round_scope`), or a change touched it since its last pass. His pass at the walk of the last version is the
last pass of each bar that he walked. So the first look at the live game of Gimme Some Slack 0.3.0 reads its new and
changed bars. It does not read the bars about what the player sees that his walk of 0.2.0 passed and that nothing
touched.

**The program computes the scope.** The run names the kind of look and the commit. The program reads the owed line
items of that kind from `round_scope` and `rerun_relation.py`. The run cannot make the scope smaller or larger. A
card's exit reads a passed look for each owed line item, so a look that lacks a line item leaves the card open.

### How a judge is started

The builder run calls one program (working name `judge_beside.py`; "The build", ticket 2):

```
judge_beside.py look <Mod> <kind of look> --sha <the commit to judge>
```

The program, not the builder, does the rest:

1. It computes the **scope**: the owed line items of that kind of look on that commit.
2. It builds the judge's **packet** from fixed inputs: the role file of that kind of look, the locked bars of the
   scope, the commit, and the evidence. At a live game the program takes the evidence itself (below). For a look
   with no game (a code fix, an art change), the evidence is the files of the commit. The builder gives the kind of
   look and the commit, and nothing else. No free text of the builder is in the packet.
3. It starts the judge in the judge's **room** (§6): a fork of the prepared judge session for that mod version and
   kind of look, when one exists and passes the blindness check; a cold start when none exists.
4. It records the verdict under the judge's own name in the mod ledger, sealed, **before** any exchange between the
   judge and the builder. The verdict names what it judged: the commit, and at a live game also the game, the build
   that the game has loaded, and the game tick of the look.
5. It returns the verdict to the builder run.

**The shape of a verdict.** A verdict is PASS, or REFUSE with one record for each Problem. Each record is a refusal
of the standing refusal contract (`src/RimMandrake/rimflow/refusal_contract.py`; `standing_rulings.md` §A refusal
carries its path to pass, his ruling of 2026-11-12). It holds the clause (the bar or the promise), the evidence, what
was observed, `would_pass`, the `smallest_fix` (what, attainable, cost) and the `criterion_verdict` (sound, flawed or
unattainable). It holds one thing more, the **key** of the fault: the line item, the input or the scene id, and the
class of the observed result (from a short fixed list: crash, wrong value, wrong place, overlap, cannot be read,
missing, extra, wrong after save and load, other). The judge fills the key; a program compares keys (the loop,
below). A refusal that lacks a field is refused by the contract and the judge is asked once more, as today.

**Only a calibrated brief's refusal starts a fix.** The standing rule holds here: "Only a CALIBRATED brief's refusal
has a consequence." The role file of each kind of look is calibrated through forks before its first refusal counts:
its planted good and bad cases must come out as planted. The refusal of an UNTESTED brief is stored and shown, and
starts no fix. The look at the live game is a new role file, so it starts UNTESTED.

**A verdict is about one build.** A verdict for commit A counts for a later commit B only by the delta rule: when
nothing between A and B touches what the look read. The same holds for a card: its completion names the commit that
its reading was made on (§8). What a look "read" depends on its kind:

- A look at code or at a check read the files that the scope's checks read (`rerun_relation.py` names them).
- A look at a picture or at a live game read **the deployed mod**, not the files of its check. A shared style def
  can change the picture of a panel whose check never reads that def. So such a look counts on the build that it
  saw. It counts on a later build only when no deployed file of the mod and no mod of its list changed (the build
  match). This holds for the line items that owe a look. A bar that owes no look (his walk passed it and no change
  touched it by the delta rule) is not looked at again; §12 puts that edge to him.

The call takes seconds to start (measured on one case: about 15 s from the launch of a fork to its first answer).
The tick is only the backstop: when a card owes a look and no run asked for one (the run died, or a hand moved the
mod), the tick starts the same program.

**At the live game.** The game stays with the builder run. The judge is started beside it and looks at the same
game. No game is loaded for a look. Four things make the look be about the work and about one state:

- **The program takes the evidence, not the builder.** At the start of the look the program takes each capture and
  each state read that the scene's contract or the walk station names. Each one carries the build that the game has
  loaded and the game tick. A capture that the builder took earlier counts only when it carries the same build and
  tick. So the builder cannot hand in the pictures of an older build, and cannot leave out the one picture that shows
  the fault.
- **The program holds the game for the look.** For the time of the look the game's driver lock is the look's
  (`game_lock.py run <game> -- <the look>`). The program gives the lock back to the builder after the seal. The
  program also reads a fingerprint of the scene (the things in the scene's cells and their state) at the start and
  at the end. A look whose fingerprint or game tick moved is void and is taken again.
- **The game is paused** for the look.
- **The program reads which build the game has loaded.** A build that was deployed after the game loaded is on the
  disk but not in the game. A look on such a build is refused with its path to pass (load the game on that build).

Where the bridge serves a reader beside the holder (§15), the judge also takes its own captures and state reads
through the bridge's looking tools (camera, screenshot, state read). It does not drive.

The step as it is built today: the run starts the judge with its own Agent tool (`roles/builder.md`, "The fresh
judge beside the game"), and the builder writes what the judge gets, under the rule that it gives none of its
reasoning. This design keeps the step and moves the writing to the program (§10).

### The judge loop

```
 look n ──▶ PASS ──▶ the look is done; its verdict stands until a change touches what it read
        └─▶ REFUSE (each Problem a record of the refusal contract, with its key)
               │  the verdict is sealed first
               ├─ the criterion is flawed or unattainable ──▶ the neutral fixer repairs the criterion
               │                                              (never the judge, never the builder) ──▶ look n+1
               ▼  the criterion is sound: a fault of the mod
        judge n becomes the fixer: it may now ask the builder; it writes the failing test, then the fix
               │  at a live game the builder, who holds the game, deploys and stages at the fixer's word
               ▼
        look n+1: a new fork of the prepared session; it gets the line items that the fix touches,
                  and nothing of look n, of the fixer's words or of the builder's answers
```

- **A refusal counts only with its concrete case.** A Problem names this input and this wrong result, and the fixer
  shows it red before the fix (the rule of `standing_rulings.md` §Touching code has a cost). A finding with no
  concrete case is polish: one line, no loop.
- **The judge fixes a fault of the mod, and only that.** His words of 12:19 AM: "Each judge that fails a mod also
  fixes it". The judge has the fault in its context, and its context is small. It asks the builder what it needs to
  know. Where only the builder has the hands (the game), the builder acts at the fixer's word.
- **A fault of the criterion goes to the neutral fixer.** His ruling of 2026-11-12 stands: "If they are found to be
  flawed, we need a process to immediately bring a neutral fixer in to repair them independent of the Judge itself so
  as not to bias towards pass = success". In a loop, the criterion is what the judge holds the work to: the bar's
  words, and the check or the scene that decides the bar. A refusal whose `criterion_verdict` is flawed or
  unattainable goes to the neutral fixer (`roles/criteria_fixer.md`), and then a fork judges again. The judge does not
  rewrite the check that it refused on. The neutral fixer never changes an owner bar, as today. §12 puts to him the
  one place where two of his rulings meet here.
- **The fixer is never a judge again.** After its decision, judge n may talk with the builder. From that moment its
  session is used up as a judge: it is never forked and never asked for a second verdict.
- **What look n+1 reads.** "All once, then changes" (his card of 2026-11-13): the first look of a scope reads all of
  it; a later look reads the line items that the fix touches.
- **One writer of a file at a time.** The fixer's session goes on in its room, with a clone from the pool added as a
  second working folder. The fixer writes and tests in that clone and lands its fix with `./publish` from that clone,
  as every writer here does. Nothing is published from a room. While a fixer holds a line item, the builder run does
  not publish a change to the files that the line item reads: the program lists them, and the builder's publish of one
  is handed back with its path to pass. The builder goes on with other files. The next look judges the **published**
  commit, which holds the fix and whatever the builder landed beside it; the delta is counted from the last judged
  commit, so the builder's changes are in it.
- **No second read of the same fix.** A fix that a look of the loop validates gets no fresh-reader ticket. Today a
  run that fixes code files such a ticket, and the ticket lane starts a cold reader. With the loop, that reader would
  read a fix that a fork has read already (about 208k weighted more for each fix, by the measured cold case). The
  sealed verdict of the look is the record of the fresh read (§10).

### How the loop ends

The loop on one line item ends at the first PASS. There is **no count of rounds** that ends it. A loop that finds a
new real fault each round is doing its work, and it goes on. Five things stop a loop, and a program can read each
one:

1. **A fix breaks an earlier fix.** Each fix of a loop leaves the test that it was shown with (red before, green
   after). The program keeps those tests for the version and runs the ones that a new fix touches. When a new fix
   turns one of them red, the fixer first classes the red test, as any failed check is classed: the earlier test is
   wrong for the new, correct behaviour (a test that pins the text "No target" when the right text is now "No target
   in range"), or the mod went back to a state that the loop already left. A test that is classed wrong is repaired
   and owes a look as a repaired check. A real return stops the loop on the line items of both fixes. Case: bar A
   wants a list in alphabetical order, bar B wants it in the order of entry.
2. **The same fault comes back.** A refusal carries the key of its fault (line item, input or scene id, class of the
   observed result). The program compares keys, not words. A look that refuses with a key that an earlier fix of
   this line item claimed to repair stops the loop on that line item.
3. **Two line items take turns.** Some fixes leave no test that a program can run: a fix of what a scene looks like
   is shown by a look. So one stop reads the record of the rounds alone. When the refusals of a version alternate
   between two line items (A, then B, then A) and the fixes between them changed a file in common, the loop stops on
   both line items. Case: bar A says "the overlay is readable at night", bar B says "the overlay does not hide the
   terrain"; one fix darkens the backdrop and the next one lightens it.
4. **The card's spend line.** The stage ceiling (his number, `stage_ceiling_tokens`) is read on the card (§8). It
   sees every loop, but late: the line is 250M weighted, about ten times the whole spend of Gimme Some Slack 0.2.0.
   So stops 1 to 3 are the ones that must work.
5. **A real stop** of §8.

On stop 1, 2 or 3 the program writes one NEEDS CONDUCTOR line with the record of the rounds. The Conductor decides,
with the options that he gave on 2026-11-13: defer the bar, repair the criterion, call it a design fault, or allow the
loop to go on. The other line items go on.

A stop does **not** read "the same bar was refused again". One bar can hold three different real faults (a crash on
an empty target, then a throw through a wall, then a fault after a save and load): three refusals on one bar with
three different keys, each one a step forward.

**The standing counts of 2026-11-12 are kept as they are.** `standing_rulings.md` §A refusal carries its path to
pass says: "The third refusal of one clause triggers repair. The third refusal also raises the alarm
`REFUSAL_NOTHING_COULD_EVER_PASS` to the Conductor", and "The fourth refused verdict on one item raises the same
alarm." In a loop the third refusal of one bar, counted in one version and across a PASS, sends that bar's criterion
to the neutral fixer for a read and raises the alarm. The loop on that bar goes on when the neutral fixer reads the
criterion sound. These counts bring a read and an alarm. They end no loop.

The evidence behind this choice (measured, on pipeline code, not on mods; `measure/fresh_reads.py`): of 395 closed
fresh reads of a fix since 2026-11-27, between 62 and 98 reported a second significant fault (16% to 25%; 62 flags
name a distinct fix, 36 flags name none). This counts reported findings; it does not say that the other fixes were
right. So about four fixes in five pass their first fresh validation. If rounds were independent, 3% to 6% of fixes
would reach a third round and about 1% a fourth (guess, ~50%: rounds on one fix are not independent). The danger that
a stop guards is a loop that spends with no progress: the Designer's coverage judge on Explosive Knockback refused 9
times in one night and charged about 90M tokens (2026-11-12). That danger is "no progress", so the stops read
progress, and the spend line bounds whatever the progress stops miss.

### The fork: what was measured

One small real case: the fresh read of one code fix (commit e1f78dc97d: `overmeasure.py`, its boundary page, its
selftest), Opus 5.5, by `roles/code_review.md`. Script and readings: `fork_measure.py`, `fork_readings.json`.

| run | seconds | weighted tokens | its first request |
|---|---|---|---|
| the prepared session (reads its role and rules, not the work) | 20.5 | 174,433 | wrote 69,208 |
| fork A: one judgement | 73.0 | 70,377 | read 80,761 from the cache, wrote 596 |
| fork B: one judgement | 43.6 | 65,142 | read 80,761 from the cache, wrote 596 |
| cold start: the same reading and the same judgement in one message | 53.9 | 208,003 | read 12,663 from the cache, wrote 56,913 |

All four are measured. The three verdicts agree (15 promises, 15 tests of the same name, no finding, PASS).

- **The fork gives what he imagined.** Each fork is a new session. Each holds the preparation. Fork B holds nothing
  of fork A (fork A's look id is absent from fork B's transcript and answer). The prepared session's transcript is
  unchanged by its forks (same sha256 before and after). 10 of 11 checks pass (`fork_measure.py check`); the
  eleventh is red for a reason given below.
- **Tokens: about one third for each look after the preparation.** A judgement from a fork cost 65k to 70k against
  208k from a cold start. The prepared session costs 174k once. One fork alone does not pay (245k against 208k). Two
  looks cost 310k against 416k (25% less). The break-even is 1.24 looks. A repair needs 1.19 to 1.33 validations on
  average at the measured refusal rate, so a preparation that served one repair only would about break even. The
  saving comes from one prepared session that serves **every** look of its kind on a mod version while its cache
  lives. A judge with a larger preparation saves more: about 1.95 weighted tokens for each token of preparation (a
  cache read at 0.05 against a write at 2).
- **Seconds: no saving on this case.** 44 s and 73 s against 54 s. The preparation is 20 s of reading; the judgement
  itself is the rest. The time that this design saves at a look is the launch, the wait for the tick and the game
  load, not the seconds of the judgement.
- **The cache life is the limit.** A fork reads its preparation from the cache only within the cache life (1 hour)
  of the last request that read it. After that a fork writes the preparation again and costs about as much as a cold
  start. Each fork's own read keeps the cache alive (said by the provider's documentation; not measured here). Looks
  of one kind can be hours apart: the in-game visits of Gimme Some Slack 0.2.0 started at 13:13, 22:35 and 04:24, so
  the cache dies between them and the preparation is paid again. A keep-warm is planned and not yet measured: while a
  version's run is live and a look of a kind is still owed, the program forks the prepared session once in 50
  minutes for a one-line answer (about 0.05 weighted for each token of preparation: about 4k for the measured case).
  It is built only after the measure of §15 shows that a cache read renews the cache life.
- **The saving of a look is about the preparation.** The measured case is a small code fix. A look at a mod reads
  more work, so the fork's own part grows and the saving stays about the size of the preparation (about 160k here).
- **A trap, measured.** The result of a fork reports under `modelUsage` the prepared session's usage plus its own
  (fork A read 244,810 by that field). The field `usage` is the fork's own (70,377). The spend of a fork must be read
  from `usage`.
- **An instruction is not a fence, measured.** The prepared session was told to read three files and to run no
  command. It ran one `grep` (on one of the three files). The eleventh check of `fork_measure.py check`, which reads
  every tool call of the prepared session against its reading list, is red on it. So the reading list is enforced at
  the launch (the tools that the session gets), not by its brief.
- **A session cannot be rewound, only forked from its end.** The CLI has no flag that resumes a session at an earlier
  message (`claude --help`, 2.1.330). So "the judge rewound to before its look" is built as a preparation that is its
  own session, made before any work is given, and forked for every look. The result is what he described.

### Where the fork applies

| look | fork? | why |
|---|---|---|
| the validation of a repair, in any loop | **yes** | this is the case he described: the second and later looks of one judge role on one mod version |
| the look at a repaired check or scene | **yes** | the same prepared reader as for a code fix; the look gets the repaired check and its two readings |
| the fresh read of a code fix | **yes** | one prepared reader for each (role file, rules) pair serves every fix of that kind while its cache lives; this was the measured case |
| the judge beside the live game | **yes** | the preparation is the role, the mod's bars and its canon pictures; each look gets only the captures of that moment |
| the art judge | **yes** | the preparation is the art brief, the canon pictures and the kept pictures of the creature; each look gets the new pictures only |
| the first look of the blind round of a version | **yes**, from a preparation made as its own session | a judge that has read the code cannot be taken back to before it. So the preparation (the role, the rules, the locked bars) is one session that ends before any work is given; the first look and every validation after it are forks of it. For the first look alone this costs 32k to 37k more than a cold start (measured case) |
| the walk-brief reader, the examiner, the coverage judge | **no** | one look each; nothing to fork for |

---

## 6. What keeps a forked judge blind

**The room.** A judge works in a room, never in the builder's clone. A room is a plain folder with its own project
folder (so its own session memory, empty). It is not a clone of the repo: it takes no clone from the pool. One room
belongs to one prepared judge session, because a session can be continued only from the folder where it was made.
Looks from one prepared session run one after the other; the program empties the room between two looks.

**What the room holds is an allowed list, for each kind of look.** The program copies the listed files from the
judged commit, and nothing else:

- the mod's source folder (`src/RimMandrake/<Mod>/`);
- the locked bars of the scope;
- the test table, cut to the fields that a judge needs for the scope: the test id, the bar, the command, and the
  paths that the check reads;
- every file, at the judged commit, that a check of the scope reads (`rerun_relation.py` names them). A helper in
  `src/RimMandrake/Utils/` that the builder changed after the lock is in the room as the builder left it, so the judge
  judges the tree of the judged commit and not a tree that never existed;
- the evidence that the program took or copied for this look.

Nothing else under `design/concepts/<Mod>/version/` goes into the room: no `polish.md` (its lines hold earlier
verdicts), no folder of an earlier blind cycle, no `passes/`, no `scene_runs.jsonl`, no `gaps_sorted.md`, and no
`evidence/fault_*.patch` (each patch is named for the fault that the builder planted). No ledger line, journal line,
cause record, `PROGRESS:` note or commit message is on the list. The room has no git history: the files are one
snapshot.

**The room of the blind round's first lane is smaller.** The first lane writes its own tests from the bars alone.
Its room holds what the Maturation Pipeline spec names for that lane: the locked bars, the mod's logic kernels and
the mod's settings as shipped. It holds no other file of the judged tree. The rest of the allowed list is copied in
only after the judge's own tests are committed.

**The fixer does not work in the room.** A judge that becomes the fixer goes on in its session, with a clone from
the pool added as a second working folder. It publishes from that clone. A room has no remote and cannot publish.

The judge's unit is started by the program with a clean environment and with no session-search tool, and where the
machine allows it, without read access to the builder's clone and the dispatcher's note folders.

Each way that the work, or the reasoning of the builder or of an earlier fixer, can reach a judge, and what closes it.
The last column says whether a program closes it (mechanical) or an instruction does.

| way in | what closes it | how |
|---|---|---|
| the prepared session read something of the work (it was prepared after the work existed) | the prepared session gets only a Read tool, limited to its fixed reading list; the **blindness check** then reads every tool call against that list, and reads the whole transcript for the markers of the work (the paths of the mod's files, its commits, its item ids); it is red on one call off the list or one marker | mechanical; `fork_measure.py check`: red on a planted read of the work, red on the real session's one `grep` off its list |
| a finding reaches the prepared session with no path in it ("the label flickers while paused") | the same limit of the tools: nothing off the reading list can be opened, and the reading list holds no text about the work | mechanical |
| the wrong session is forked, or a later point of it | the program records the prepared session's id and the sha256 of its transcript; it forks only that id, and refuses when the hash has changed | mechanical |
| a fork is seeded from a judge that has read the work or talked to the builder | a session that was given a packet is never forked; only the recorded prepared session is. The preparation is its own session and ends before any work is given | mechanical |
| the packet carries the builder's words | the program builds the packet from an allowed list of fields; the builder gives the kind of look and the commit only | mechanical |
| the builder picks or times the evidence (the pictures of an older build; four of five captures) | the program takes each capture that the scene's contract or the walk station names, at the start of the look, stamped with the loaded build and the game tick; a capture of the builder counts only with the same stamps | mechanical |
| the builder changes the game during the look | the look holds the game's driver lock; the program compares the scene's fingerprint and the game tick at the start and the end | mechanical |
| a file about the work: `polish.md`, an earlier blind cycle, `passes/`, the fault patches, the ledger notes of the item, `PROGRESS:` notes, the journal, the cause records, earlier verdicts | the room's allowed list does not hold them | mechanical |
| a script that the judge runs opens such a file | the same: the script runs in the room, and the room does not hold the file. A check of the judge's transcript after the look is a second detector only; it cannot see what a script opened | mechanical where the room is the boundary |
| a commit message or a diff | the room holds one snapshot of the listed files and no git history | mechanical |
| the session memory folder of the project, a search of old sessions, an MCP tool | the room is its own project folder with an empty memory folder; the judge role gets no session-search tool | mechanical |
| environment variables, temp files, process arguments | the program launches the judge in its own unit with a clean environment; it is not a child that inherits the builder's | mechanical |
| the builder or the earlier fixer sends words to the judge | no message path exists before the verdict is sealed; after it, the judge is the fixer and never judges again | mechanical |
| an earlier pass tells the judge the answer | the packet names the scope neutrally ("these line items"), never "the fix of Problem X" | mechanical |
| inside the blind round: the judge sees the code before it writes its own tests | the room of the first lane holds no file of the judged tree outside the lane's list; the rest is copied in after the judge's tests are committed | mechanical |
| the fixer's test is named for the fault that look n found, so look n+1 learns what look n found | **not closed.** The fresh reader of today accepts this. The fixer names its test for the behaviour ("target in range is shown"), not for the review ("fix of the judge's finding") | **instruction** |
| the live game shows it (a debug message, a letter, a dev-mode note that the builder left) | the scene is the one that the scene library stages; the builder leaves no text in the game; the judge reads the game's own state | **instruction**, and the scene contract |
| comments and test names in the work ("we ruled out the event order; do not look there") | **not closed.** These are part of the work and the judge reads them. The builder role and the fixer step say: no reasoning about the review in the work. A judge that meets such a comment names it as a finding | **instruction** |

**The check that is red when a prepared judge session holds evidence of the work** exists in this folder
(`fork_measure.py blind <transcript> <marker>...`, and the reading-list check inside `fork_measure.py check`). It was
red on a copy of the prepared transcript with one planted read of the work, and green on the real prepared session
for the markers. Ticket 2 of "The build" moves both into the program.

**What freshness does not give.** Forks of one prepared session share one preparation and one model. They are blind
to the builder's reasoning. They are not different minds: a fault that one fork cannot see, the next fork probably
cannot see. Two things answer this, and both exist: the blind round's first lane writes its own tests from the bars
alone, and his walk. The third is the calibration of each look's brief through forks, which §5 makes a gate.

---

## 7. The delta rule at every step

His order: evidence is gathered for the delta only. In this design that order reads the same at each step:

| step | what is measured after a change | what is not |
|---|---|---|
| an offline check | the checks that the change touches (`rerun_relation.py`) | a check with a clean pass that nothing touched |
| an in-game check | the scenes that the change touches, on the build as deployed | a scene whose inputs did not change; a whole table because the build hash moved |
| an art change | the changed pictures are looked at, and each check that reads a changed file runs again (an icon that grew from 16 to 64 pixels can cover the next button: the check of that button reads the icon) | the bar that the art belongs to is not validated whole |
| a change outside the mod (another mod on the list, the game's build) | every row records the mod list and the game build that it ran on; a row of another list or build does not count (the build match) | nothing is run again while those stay the same |
| a look by a judge | only the line items that are new or changed in the version, or touched since their last pass; the first look of a scope reads all of it once; a later look reads the line items that the fix touches | a line item that an earlier look or his walk passed and that nothing touched |
| a look at a picture or at a live game | it counts on the build that it saw; after a change to any deployed file of the mod it is taken again, for the line items that owe a look | a bar that owes no look is not looked at because the build moved |
| a context reload | nothing | every row of the last segment stands |
| a card | a program reads the rows; a row of an earlier build counts when nothing that its check reads changed; a check whose relation cannot be read runs again | "run the whole card again" is never a step |
| a new version | the bars that are new or changed (the one blind round, `round_scope`) | the bars of the last version |

**The program that flags more.** `src/RimMandrake/rimflow/overmeasure.py` (landed 2026-12-01) reads each in-game run
and each Stage 6 brief in the tick, and files one fixed ticket for each cause when a run executed a check that had a
clean pass and that nothing touched. This design gives it more to read (ticket 6): the packet of each look
(a look whose scope holds an untouched, passed line item is over; his pass at the walk of the last version counts as
the earlier pass of each bar that he walked), and the checks that a segment ran after a reload (a check run again
only because the session is new is over). The other direction has no flag and needs none: the program, not the run,
computes the scope of a look, and a card's exit reads a look for each owed line item, so a scope that is too small
leaves the card open.

---

## 8. What stops the run, and what the tick does

### Real stops

| stop | what the run does |
|---|---|
| his hold on the mod (`mod_owner_hold.json`) or `./pipe off` | it finishes the act in hand (one check run, one published fix), writes its state, releases the game, and ends |
| the account line (`./acct` sends the save warning, then the order) | it writes its state and ends; the account plan starts it again |
| the spend line of a card is passed (the stage ceiling, his number) | it finishes the act in hand, writes its state and ends, with a NEEDS CONDUCTOR line |
| a system failure (killed, timed out, the machine) | nothing; the tick sees the dead run, voids what was in flight, and starts a segment from the records |
| nothing is left but his acts | it ends with "ready for his walk", or with the line item parked on his act (a flight test, kept art, a spend, a publication) while it finishes the rest first |

**Not stops:** a complete card; a full context (a reload); a judge at work (the run goes on, or waits warm); a busy
game (the run takes another game, or does other cards).

**How a stop reaches a live run.** Today a hold, a `pipe off` and the stage ceiling only keep the tick from a new
launch, and the rule says "a run that is already live finishes". That was enough while a run was one stage long. A
run for a whole version has no next launch, so each of these three stops must reach the run itself. The tick writes
a stop order for the run. The run reads its orders at each turn: after each recorded act, and before it turns to a
card. The channel is the one that the account plan uses for its save order to live runs. The tick checks that the
order was taken: a run that is still live two turns after the order is cut from outside, and the cut voids only the
act in flight.

### The tick

Each 60 s the tick, for each advancing mod:

1. reads the cards (the exit readings that exist today in `maturation.py`), and writes a card's completion to the
   stage record itself when its exit reading is met. No steward run confirms a reading that a program made. The
   completion names the commit that the reading was made on. "Complete" is always read against the mod as it is now:
   a completion on commit A counts on commit B only when nothing between them touches what the card's exit reads. So
   a completion that was written a moment after the builder published B does no harm: on B the card reads open until
   the touched checks are green;
2. starts a builder run when the mod has none, cards are open, and no real stop holds it;
3. starts a judge that a card owes when no run asked for it;
4. never ends a run because a card is complete, and never starts a second builder run on a mod;
5. writes the stop order for a live run when a hold, a `pipe off` or a passed spend line names its mod;
6. **reads progress from a run that does not end.** Today the tick judges a run when it ends: did the count of
   refused bars fall? A run for a whole version does not end, so the tick reads it while it lives, at two moments:
   - **At each reload**, with today's own test (`progressed`): a segment that ends with the same open line items as
     it started gets the stop order and a NEEDS CONDUCTOR line. That is today's rule "never a second automatic try
     at the same refusals", read on a segment in place of a run. A segment is about as long as a run of today
     (measured: 63 requests for each work run of Gimme Some Slack 0.2.0; a segment is about 76 by the model of §4).
   - **Each hour**, for a run that has not reloaded: a run with the same open line items and no recorded act (a
     check run, a published fix, a look, a progress note) since the last reading gets one NEEDS CONDUCTOR line. The
     hour **ends no run**. Measured on the work and driver runs of the three versions (`measure/act_gaps.py`): of
     1,373 gaps between two recorded acts, 10 were longer than 60 minutes (69.6 and 72.5 minutes on Gimme Some Slack
     0.2.0), so an hour that ended a run would have ended working runs. The line is the line of the alarm that exists
     for a mod with nothing live on it (`OPS_MATURATION_IDLE_ADVANCING_MOD`, 60 minutes), now also read on a mod
     whose run is live. A run that is hung is found by the program that reads a run's sign of life, as today;
7. writes a NEEDS CONDUCTOR line for what no program can resolve: a loop that stopped on a circle, a passed spend
   line, a refusal that names no path.

### The stage ceiling, the trial counts and the void rule

- **The stage ceiling stays, read on the card.** It is his limit (his card of 2026-11-15 and his order of
  2026-11-24). Today it sums the runs that stand at a stage, and it only gates a launch. A run that crosses cards
  marks the card that it works on (one line when it turns to a card); the program splits the run's tokens at those
  marks. The number does not change. A passed line reaches the live run as a stop order (above).
- **A mark is checked against the acts.** The run writes its own marks. A run that marks a complete card while it
  works on another one would move its spend off the card that pays. So the program reads the acts that the run
  recorded between two marks (rows, looks, fixes): where they belong to another card than the mark, the tokens count
  on the card of the acts.
- **Every launch has a card that pays for it.** A look, a fix by a judge, a preparation and a reload are started by
  a program, and the program names the card before the launch. Their tokens count on that card. A segment's tokens
  before its first mark count on the card of the last mark of the segment before. No token of the version is on no
  card. Otherwise a builder that spends little could call judges that spend much, and no line would see it.
- **A trial is one attempt at one line item.** Today a trial is a run: one automatic run for each visit, one cycle
  for each blind visit, "never a second automatic try at the same refusals". With one run across cards, the unit of a
  trial becomes the attempt: one look, one run of a scene, one fix.
- **A void voids the attempt in flight, not the run's finished work.** A killed run leaves rows that it recorded
  with their build identity; those rows stand, because a verdict about a mod reads the mod. The look, the scene run
  or the fix that was in flight is void and spends no trial. A fork that died is forked again.
- **A kill gives back the tokens of the attempt in flight, and no more.** His card of 2026-11-18 takes a void run
  off the ceiling. Today `void_units` takes the whole of a run that was killed before it wrote a result. For a run
  of a whole version that would give back everything: a run killed at hour 10, after 40M weighted, would hand all 40M
  back to the ceiling, and the next launch would get the whole ceiling again as its cap. So the void is counted from
  the last act that the run recorded before the kill (its last row, look, published fix or progress note) to the
  kill. The tokens before that act stay on their cards. §12 puts this reading of his card to him.
- **A reload spends nothing.** It is not a trial, a turn, a look or a cycle.
- **A look that is taken again for a fault of ours is not a system failure.** A look whose game tick or scene
  fingerprint moved, or that the blindness check refused, is taken again once. Its tokens count on its card. A
  second such look in a row on the same scope stops with a NEEDS CONDUCTOR line: the same input is never sent a
  third time unchanged.

---

## 9. Before and after, in figures

The before column is measured on the last three versions that went through the pipeline. Sources: each mod's
`version/stage_record*.json` and `version/run_spend.jsonl`, the tick's log
(`D:\ClaudeWork\rimmandrake\dispatcher\maturation\ticks.jsonl`), the deploy logs, and the transcripts of the runs.
The scripts and their outputs are in `measure/` in this folder (`measure.py`, `measure2.py`, `ticks.py`,
`coldread.py`, `out_*.txt`, `README.md`).

### Before (measured)

| | Gimme Some Slack 0.2.0 | Pyrelands 0.2.0 | FlowWorks 0.1.0 |
|---|---|---|---|
| runs | 16 | 10 | 104 |
| runs that crossed a stage | 0 | 0 | 10 |
| boundary runs (steward, confirm, route, advance) | 7 (2.7 h, 4.0M) | 4 (5.5 h, 3.0M) | 23 (15.7 h, 19.9M) |
| work runs / driver runs / blind judge runs | 5 / 3 / 1 | 2 / 2 / 2 | 58 / 18 / 5 |
| tokens of all runs | 25.5M | 28.8M | 254.5M |
| span from first move to pass | 36.6 h | 76.7 h | 351.4 h |
| the tick read "a run is live" (the tick's state; the wall time of the runs sums to 17.1 h, 36.2 h and 141.8 h) | 20.8 h | 27.8 h | 191.0 h |
| tick time in launched, settling and launch wait | 2.1 h | 0.9 h | 10.4 h |
| his hold and his walk | 7.2 h | 47.9 h | 49.7 h |
| gap from the end of one work run to the start of the next, at a measured move | 23, 97, 246, 412 min | 5, 63 min | 23 moves, median 149 min |
| spent before each run's first new act, summed | 9.5M of 23.3M read from transcripts | 4.5M of 28.0M | 60.8M of 232.7M |
| cold deploy and game load, per driver run | 3 driver runs | 2 | 18 |

- A cold deploy before a visit or a walk (the game stopped, the mod deployed, the game started): 13 measured, 1.5 to
  12.1 min, median 3.7 min (`measure/cold_loads.py`). The game's own load to a map and the staging come on top:
  UNMEASURED.
- The split of tokens between work runs and judge runs is from the run records (`measure2.py`). `coldread.py` reads
  the transcripts and can count the requests of a resumed session on the earlier of its two runs, so its split by
  kind differs for Pyrelands (judge 7.1M and work 2.0M there, against 3.9M and 6.0M by the run records). The design
  uses `coldread.py` only for the tokens before a run's first act and for the context figures.
- The gaps contain his holds, stops and waits for a slot, so they are an upper bound of what a stage move costs.
- "Spent before the first new act" contains the run's real reading, so it is an upper bound of what was read again.
- A cold start: 309k to 687k weighted before the first new act (medians by kind of run, Gimme Some Slack 0.2.0).

### After (this design, for the path of Gimme Some Slack 0.2.0)

| | before | after | the saving is |
|---|---|---|---|
| runs of the version | 16 (none crossed a stage) | 1 builder run, its looks, 1 walk-brief reader | measured before; the design after |
| boundary runs | 7 runs, 2.7 h, 4.0M (17% of the 23.3M read from the transcripts) | 0: a program reads the exit | the cost is measured; that all of it goes is the design's claim. The builder does the routing part in its context (small; guess) |
| tick time in launch and settle | 2.1 h | minutes: one launch | the cost is measured; launches of looks and reloads take some of it back (guess: minutes) |
| waits at stage moves | up to 13.0 h in 4 measured moves | none for a move; holds and slot waits stay | an upper bound |
| cold game loads in one stay at a game | one for each driver run (3) | one for each stay; a fix that changes C# still loads the game | measured count; 3.7 min each, staging UNMEASURED |
| context segments of the builder's work | 8 work and driver runs | about 8 segments: one cold start and about 7 reloads | **no saving in count** (guess, ~60%: the context grew 2.07M tokens over 592 requests; a segment grows from about 135k to 400k) |
| tokens before the first new act of those 8 | 5.7M | 1.6M to 2.7M | about 3M to 4M (guess, ~50%: a reload reads the run's own state, not the mod cold) |
| the validation of one repair | a cold reader: 208k and a launch by the tick | a fork: 65k to 70k, started at once | measured on one small case, and only while the preparation is in the cache; about one third of the tokens |
| tokens of the version | 23.3M (transcripts) | about 16M to 19M | **20% to 30%** (guess, ~50%); 17% is the measured boundary runs, less the part of them that stays (below) |
| wall time of the version | 36.6 h | 4.8 h of measured cost goes (13%); the gaps hold up to 13 h (35%) | the two overlap in part: of the 2.7 h of boundary runs, 1.5 h is inside the four measured gaps and 1.2 h is at moves that the 13 h does not measure; the 13 h is an upper bound |

**Costs that the first estimate of the tokens left out** (the blind reviewer's reading, taken; they move the saving
from "about 30%" to 20% to 30%):

1. The walk-brief reader stays. Today's pre-human steward did that work, and it is inside the 4.0M of boundary runs
   that the estimate counted as saved.
2. The looks at the live game are new. Today nothing does that work, and each look carries pictures.
3. The preparation of a judge is paid again when two looks of one kind are more than an hour apart. The in-game
   visits of Gimme Some Slack 0.2.0 started at 13:13, 22:35 and 04:24.
4. Each look fills a room: a copy of the allowed files (seconds and megabytes, not tokens).
5. The look at each repaired check is new (§4).

What the figures say plainly:

- The large measured saving is the **ceremony**: the boundary runs and the waits. That is what he ruled out.
- "One context" does **not** cut the number of context segments: today's runs already fill their contexts (mean
  260k to 400k tokens, the largest 805k). It cuts what each new segment must read (its own state, not the mod cold),
  and it keeps the game.
- The fork saves **tokens** at each look after the first, not seconds.
- The speed that he expects from the judge loop comes from the start of a look in seconds instead of a tick, a
  settle wait and a cold run. That part is not measured: no loop of this kind has run yet.
- The table is about one mod. A run that keeps a game or a slot while it waits can make another mod wait. §4 gives
  the two rules against that (a game is held only while the next act needs it; a look rides on its run's slot). The
  effect on the throughput of several mods is UNMEASURED.
- In FlowWorks 0.1.0, 10 of 104 runs are placed at more than one stage by the status page. The other 94, and every
  run of the other two versions, worked in one stage only.

---

## 10. Each rule that this design changes or removes

| rule that stands today | where it stands | what replaces it |
|---|---|---|
| The tick launches one run for each stage: a builder at the Offline build, a judge at the blind challenge, a live driver at in-game acceptance | `design/specs/2026-11-13-maturation-pipeline.md` §5 Dispatch; `maturation_dispatch.py` (`ROLE_OF_STAGE`, `decide`) | One builder run for the version. The tick starts a run only for a mod that has none. |
| A steward run confirms each exit and advances the mod ("the program never advances") | the same spec, §5 "Who does the Conductor's hand steps now"; `maturation_autonomy.py` | The program that reads the exit writes the card's completion. A steward run is kept for a state that no program can resolve. |
| A run that ended is judged 180 s later, and the next run starts after that | `settle_s` in `maturation_dispatch.json` | Unchanged for the end of a run. It no longer sits between two stages, because no run ends there. |
| "A resume never crosses a blind boundary. A blind judge, the fresh reader of a fix, an examiner, a challenger and the coverage judge always start fresh." | root `CLAUDE.md` §Touching code has a cost; `left_open_continue.py` (`blind_role`); `sleep-and-resume/findings.md` rule 1 | They start fresh, **or as a fork of a prepared judge session that passed the blindness check**. A fork is not a resume of a judgement: the prepared session never saw the work. A session that gave a verdict is still never resumed as a judge. |
| "After a fix in a code review, one fresh reader ... reads the fixed file once ... If that reader also finds a significant thing, the reader fixes it ... flags the file ... There is no third read." | root `CLAUDE.md` §Code is clean when its promises are tested | **For a mod's line items:** the loop of §5 goes on until a judge passes, with its stops. **For pipeline code: unchanged** (the flag and the weekly examination stay); only the reader may be a fork. His words of 12:19 AM name the mod. |
| "Each mod version gets one blind round" and "the judge repairs each Problem in the round, test first; one fresh reader validates each mod repair" | root `CLAUDE.md` §Each mod version gets one blind round; his card of 2026-11-29 | The one round stays (one full read of the scope). The validation of a repair repeats until it passes, by forks. A second full round is still the Conductor's decision. |
| The road back: "a failed line item goes to the lowest stage that can show it"; a mod fault that could not be fixed in the sitting "moves the mod back a stage" | the Maturation Pipeline spec §3, §4 Stage 6; root `CLAUDE.md` §Touching code has a cost | A failed line item opens the cards whose exit reads it. The same run repairs it. No run ends and no stage record moves back; the card reads open until the rows are green. |
| On his hold: "A run that is already live finishes." | the Maturation Pipeline spec §5 Dispatch; `standing_rulings.md` §Owner hold | A live run finishes **the act in hand** and stops at its next turn. A run for a whole version is too long to "finish" under a hold. |
| The stage ceiling sums the runs that stand at a stage | `maturation_dispatch.py` (`stage_spend`, `ceiling_gate`) | The same number, read on the card by the marks of the run. |
| A trial is a run (one automatic run for each visit, one cycle for each blind visit) | `ingame_auto_runs_per_visit`, `blind_auto_cycles_per_visit` | A trial is one attempt at one line item. |
| A void voids a run | `maturation_dispatch.py void`; root `CLAUDE.md` §Stops that the work did not cause | A void voids the attempt in flight. The rows that the run recorded stand. |
| The blind judge "starts cold, from its own brief" | `maturation_dispatch.holder_launch` | The judge's preparation is its own session, made before any work is given. The first look of the round and every validation are forks of it. The judge never starts in the builder's session. |

Rows that the blind review added:

| rule that stands today | where it stands | what this design does with it |
|---|---|---|
| "If they are found to be flawed, we need a process to immediately bring a neutral fixer in to repair them independent of the Judge itself"; "Only a CALIBRATED brief's refusal has a consequence"; every refusal holds `would_pass`, `smallest_fix` and `criterion_verdict`; "The third refusal of one clause triggers repair" | `standing_rulings.md` §A refusal carries its path to pass (his ruling of 2026-11-12); `refusal_contract.py` | **Kept, all four.** The judge of a loop fixes a fault of the mod only. A flawed or unattainable criterion goes to the neutral fixer. A look's brief is calibrated before its refusal starts a fix. The verdict of a look is a record of the contract. The third refusal of one bar sends its criterion to the neutral fixer and raises the alarm (§5). |
| "The agent that classes a check wrong repairs it in the same sitting and runs it again." | root `CLAUDE.md` §Touching code has a cost (his ruling of 2026-11-20) | **Narrowed in two places.** A judge of a loop that finds the check wrong does not repair the check: the neutral fixer does (the row above). A builder that repairs a check of its own mod still repairs it in the sitting, and the repaired check then owes a look by a fork before its row counts (§4). A driver or a judge that is not the maker and not in a loop repairs as today. |
| "A run that fixes code files the fresh reader of its fix as a ticket ... the ticket lane launches the reader"; `fast_add.py status` closes a fast add when "the fresh reader ticket is filed" | root `CLAUDE.md` §Code is clean, §A fast add; `fresh_reader.py`, `fast_add.py` | A fix that a look has read gets no ticket: the sealed verdict of the look is the record of the fresh read. `fresh_reader.py file` files nothing for a fix that has that verdict. `fast_add.py status` counts the verdict as it counts the ticket. Without this, each fix would be read twice. |
| The run starts the judge beside the game with its own Agent tool, and the builder writes what the judge gets; "never a third look at the same picture" | `roles/builder.md`, "The fresh judge beside the game"; root `CLAUDE.md` §A fresh judge may judge beside the live game; `standing_rulings.md` §A fresh judge beside the live game | The step stays. The program writes what the judge gets and takes the evidence (§5). The stop level is reworded so that it is not read as a count of rounds: "never a second look at a picture that did not change". |
| A void run is taken off the stage ceiling whole | his card of 2026-11-18; `maturation_dispatch.py` (`void_units`) | The tokens of the attempt in flight are taken off, counted from the last act that the run recorded (§8). |
| A hold, a `pipe off` and the stage ceiling stop the next launch | `maturation_dispatch.py` (`decide`, `ceiling_gate`) | Each one also writes a stop order that reaches the live run (§8). |
| The tick judges progress when a run ends | `maturation_dispatch.py` (`decide`, the `stopped` reading) | The tick reads progress at each reload and each hour of a live run (§8). |
| A fix inside a mod's stage is made by the fixer role on its model | `infrastructure/agents/Agent_Policy.md` | The policy does not change. In a loop, the fix that a fixer run made is made by the judge, on the judge's model (Opus). |
| The list of real stops; "The loop repeats until a judge passes the work" | root `CLAUDE.md` §A stage is a report card (written by the design run) | Corrected with this merge: the spend line is on the list; the loop is said for a mod, with the neutral fixer for a criterion and "no third read" for pipeline code. |

**No text keeps the old rule after the build.** Each row of this section is a text. The ticket that makes a row
true rewrites the row's text in the same publish as its code, and its tests read the new text where a test pins the
old one (§14 names the texts of each ticket).

**What does not change:** the eight stages, their names and their order on the page; the locked bars; the exit
condition of each stage; the Designer; preflight; the blind round's two lanes, tests first; the scene kinds and the
seven outcomes; the build match; the walk brief with no veto; his walk; his five acts; his holds; the account plan;
the model of each role (`infrastructure/agents/Agent_Policy.md`); one driver for each game.

---

## 11. What stays his

- **His walk** (the pass of a version: gameplay, fun, theme, UI). The builder run ends at "ready for his walk".
  After his walk, a Problem opens the cards that read it, and a builder run takes it from the records.
- **His other four acts:** a live flight test of a flyer, a replacement of art that he kept, a money spend, and
  publication outside the private repos. A line item that needs one of them is parked on his act; the run does the
  rest first.
- **His holds and his stops** bind the run as they bind the tick.
- **The early look** (`early_look.py`) is offered as today; nothing waits for it.

---

## 12. The choices that this design took for him, and the three that are now his

Each choice is the obvious reading of his words or of a standing rule. The blind reviewer read each one against the
evidence (`blind_review.md`, "CHOICES TAKEN FOR THE OWNER"). Three of them touch his own rulings: the design keeps the
ruling that stands, and the question goes to him on `one_page.md` with its evidence.

**Questions that are his (the design keeps his standing ruling until he answers):**

- **Who repairs a check that a judge finds wrong.** Two rulings of his meet. 2026-11-12: a flawed criterion goes to
  "a neutral fixer ... independent of the Judge itself so as not to bias towards pass = success". 2026-11-20: "The
  agent that classes a check wrong repairs it in the same sitting". And tonight: "Each judge that fails a mod also
  fixes it." The design reads them so: the judge of a loop fixes the **mod**; a wrong **check, scene or bar text** goes
  to the neutral fixer; a builder that repairs its own check owes a look. Evidence for the stricter reading: on
  2026-11-16 the Contagion judge marked all 25 of its own criteria sound; a judge that rewrites the check that it
  refused on can make its own refusal go away. The cost: one more run (the neutral fixer) each time a check is wrong.
- **Whether a look ever goes back to a bar that his walk passed.** His words of 10:47 PM bind: "only about things that
  actually changed". So no look reads a bar that his earlier walk passed and that no change touched. The edge: a
  shared drawing file (a GUI style def) can change the picture of such a bar, and the bar's check does not read that
  file, so the delta rule does not see the touch. By the design that picture is first seen again at his walk.
  Evidence: the reviewer's case, and FlowWorks, which his walk sent back twice for faults of draw and UI after every
  check had passed. The other choice: a change to a shared drawing file makes every look bar of the mod owe a look
  again (more looks, about one fork each).
- **What a kill gives back.** His card of 2026-11-18 takes a void run off the stage ceiling. For a run of a whole
  version that reading gives back everything that the run spent. The design gives back the tokens of the attempt in
  flight only, counted from the run's last recorded act (§8). Evidence: a run killed at hour 10 after 40M weighted
  would get the whole ceiling again as its next cap (`holder_cap`).

**Choices that the reviewer read as supported:**

1. **The refusing judge makes the fix of a fault of the mod.** The builder answers its questions and is its hands at
   the game. (The fault of a criterion is the first question above.)
2. **The loop has no count of rounds.** It stops when a fix breaks an earlier fix, when the same fault comes back,
   when two line items take turns, on the card's spend line, or on a real stop. The counts of his ruling of
   2026-11-12 stay as they are (§5).
3. **The loop to a pass applies to mods; the "no third read" rule stays for pipeline code** (§10).
4. **The context is reloaded at his 400,000** (§4).
5. **On his hold, a live run stops at its next turn** and does not finish the version (§8, §10). It is built in the
   same ticket that keeps a run alive across cards.
6. **Every look of a blind round is a fork of a preparation that saw no work**, the first look included (§5).
7. **A program completes a card.** A steward run no longer confirms a reading that a program made (§8).
8. **One writer of a file at a time.** While a judge fixes a line item, the builder does not publish the files of
   that line item (§5).
9. **A game is held only while the next act needs it, and a look takes no run slot of its own** (§4).

**Choices that the merge added:**

10. **A check that the builder repaired owes a look by a fork** before its row counts (§4).
11. **The program, not the builder, takes the evidence of a look at the live game, and holds the game for the look**
    (§5).
12. **A look at a picture counts on the build that it saw**; after a change to a deployed file of the mod it is
    taken again, for the line items that owe a look (§5).
13. **A fix that a look has read gets no fresh-reader ticket** (§5, §10).

---

## 13. Offline simulation: yes

**Yes, for the two state machines of this design, as the real code against fakes.**

- **The tick's launch decision** already runs offline: `decide` in `maturation_dispatch.py` is pure over facts, and
  `selftest_maturation_dispatch.py` drives it with planted facts and a fake clock. The cards and the "one run, no
  second run" rule are new cases of that same simulation.
- **The judge loop** (look, verdict, fixer, fork, the stops, the third-refusal sign) is a small state machine in
  the new program. Its simulation is the real code with a fake judge: a function that returns planted verdicts. It
  covers the paths that are rare and costly live: a fix that breaks an earlier fix, the same fault again, a fork that dies, a prepared session
  whose hash changed, a look voided for a fenced read.
- **Not simulated:** the fork itself and the prompt cache (measured live, `fork_measure.py`), and the reload inside
  the unit (one live run of a planted case).

---

## 14. The build, in an order that the live mod can meet at every step

Nothing here is built. The design run built only the fork measurement. Each ticket carries a red acceptance test: each
promise on `boundary.md` names the ticket that builds it as `(PLANNED: <ticket>)`, and the ticket's check is red
while the page still holds its mark. The run that builds a ticket writes the tests of its promises in
`src/RimMandrake/rimflow/selftest_report_cards.py`, sees each one red on a planted fault, and removes its marks;
`./publish` refuses a page whose promise has no mark and no test (`boundary_check.py`). Each ticket also rewrites the
texts of the rules that it changes, in the same publish as its code. The build waits for the Conductor's read of this
merge (`RIMMANDRAKE_LAUNCH_BLIND_REVIEW_OF_PIPELINE_DESIGN_WHEN_FABLE_ENDS`).

**The rule of the order.** After each ticket lands, the pipeline is whole for a mod that is live on it. The blind
review found that the first order was not: a run kept alive across cards, with nothing else built, could not be
stopped by his hold, got its whole spend line back after a kill, and was never read for progress. So the ticket that
keeps a run alive carries those three parts itself.

1. **One builder run across the cards, with the stops that reach it**
   (`RIMMANDRAKE_COMPLETE_CARDS_IN_ONE_RUN_STOPS_REACH_IT`). In one publish:
   - `maturation.py` writes a card's completion, with its commit, when the exit reading is met; no steward run for a
     reading that a program made; the tick starts no second builder run and ends none for a card; the builder's brief
     tells the run to go on to the next open card;
   - the stop order: his hold, a `pipe off` and a passed spend line reach the live run at its next turn, and a run
     that does not take the order is cut;
   - the kill: only the tokens of the attempt in flight are taken off the ceiling, counted from the run's last
     recorded act;
   - progress: the tick reads a live run at each reload and each hour.
   - Until ticket 2 lands, a card that owes a judge gets the judge from today's launchers (the tick's blind judge, the
     fresh-reader ticket, the builder's Agent tool at the game). Nothing waits for the new judge program.
   - Texts: the Maturation Pipeline spec §5 (a run for each stage; "the program never advances") and the tick's
     docstring in `maturation_dispatch.py`; root `CLAUDE.md` §Touching code has a cost ("moves the mod back a stage.
     The run files that line itself"); `standing_rulings.md` §Owner hold ("A run that is already live finishes");
     root `CLAUDE.md` §Stops that the work did not cause (what a void takes back); `design/RimMandrake/
     maturation_pipeline.md` §9.
2. **The judge program, with its room** (`RIMMANDRAKE_BUILD_JUDGE_BESIDE_LISTED_ROOM_PROGRAM_EVIDENCE`). New
   `judge_beside.py`: the room as an allowed list for each kind of look, and the smaller room of the first lane;
   `prepare` (a session with only a Read tool on its reading list; the blindness check); `look` (the scope computed
   by the program, the packet from allowed fields, the evidence taken by the program with the loaded build and the
   game tick, the game's lock held for the look, a fork or a cold start, the verdict as a record of the refusal
   contract with its key, sealed); the calibration gate; a fork's spend read from `usage`; no fresh-reader ticket for
   a fix that a look has read. First users: the fresh read of a fix and the look at a repaired check.
   - Texts: root `CLAUDE.md` §Touching code has a cost ("A resume never crosses a blind boundary", with the fork
     line) and §Code is clean ("files the fresh reader of its fix as a ticket"); the fast add's close condition
     (`fast_add.py status`, root `CLAUDE.md` §A fast add); the blind rule in `left_open_continue.py`;
     `design/specs/2026-11-25-sleep-and-resume/findings.md` rule 1; `roles/builder.md` "The fresh judge beside the
     game" (who writes what the judge gets) with root `CLAUDE.md` §A fresh judge may judge beside the live game.
3. **The judge loop and its stops** (`RIMMANDRAKE_BUILD_JUDGE_LOOP_MOD_FIXER_NEUTRAL_CRITERION_KEYS`). The record of
   rounds on a line item; after a sealed refusal, the judge as the fixer of a fault of the mod, and the neutral fixer
   for a criterion; one writer of a file at a time, and the fixer's clone; the fork that validates the published
   commit; the three stops that a program reads (a fix breaks an earlier fix, with the fixer's classing first; the
   same key again; two line items take turns); the standing counts of 2026-11-12; the look that a repaired check
   owes; the blind card's exit reads a repair as validated by its fork.
   - Texts: root `CLAUDE.md` §Each mod version gets one blind round ("One fresh reader validates each mod repair"),
     §Touching code has a cost ("A blind judge that sees a fault fixes the fault"; "The agent that classes a check
     wrong repairs it"), §A fresh judge may judge beside the live game and `roles/builder.md` ("never a third look
     at the same picture", with the selftests that pin those words: `selftest_fresh_judge_beside_game.py`,
     `selftest_touching_code_cost_rule.py`); `.claude/agents/rm-judge.md`; `standing_rulings.md` §One blind round
     per mod version.
4. **The reload inside the unit** (`RIMMANDRAKE_RELOAD_BUILDER_CONTEXT_INSIDE_UNIT_GAME_STAYS`). The unit starts a
   fresh session from the state file when the session ends with "state saved, restart me"; the game lock, the clone
   and the staged scene stay; the checkpoint records the game state; the new segment reconciles first; a cause record
   of an older build is marked; the wake of a waiting run. Until it lands, a run that passes the holder ceiling ends
   and the tick starts it again from the packet, as a pilot's holder does today: the work is safe, and the game is
   loaded again.
   - Texts: `roles/builder.md` §Your context.
5. **Spend is booked on the card** (`RIMMANDRAKE_BOOK_SPEND_ON_CARD_EVERY_LAUNCH_HAS_ONE`). The run's card marks,
   checked against its recorded acts; a card for every launch; the ceiling read on the card; a trial as one attempt;
   a look that is taken again for a fault of ours; a look rides on its run's slot, under the machine's load line; the
   release of a game at a card mark. Until it lands, a run's tokens count on the stage where the status page places
   the run, as today.
   - Texts: `design/specs/2026-11-19-stage-ceiling/boundary.md`; the `_stage_ceiling_doc` of
     `maturation_dispatch.json`.
6. **The over-measure program reads looks and reloads**
   (`RIMMANDRAKE_EXTEND_OVERMEASURE_TO_LOOKS_RELOADS_WALK_PASS`). A look with an untouched, passed line item is over;
   his pass at the walk of the last version counts as the earlier pass; a check run again only for a new session is
   over.
   - Texts: `design/specs/2026-11-30-overmeasure/boundary.md`.

Ticket 1 alone makes his ruling of 12:16 AM true for Gimme Some Slack 0.3.0, and safe: the run goes on past a
complete card, and a hold, a kill and a stall are each read on that run. Ticket 2 brings the fork to the fresh read of
a fix. Ticket 3 makes the loop. Tickets 4 to 6 each make a cost smaller, and none of them is needed for safety.

**The first tests are the hostile cases, before any saving is counted:** a verdict that arrives after a new commit;
a build on the disk that the game has not loaded; the pictures of an older build handed to a look; a bridge call
that changes the scene during a look; a link in the capture folder; a `polish.md` line with an earlier verdict in the
room; two fixes that pass alone and fail together; a hold placed on a run that is two hours into a version; a kill at
hour 10. For each case the machinery refuses the result or says exactly what still counts. Each one is a promise on
`boundary.md`.

**No change was made to the live pipeline by the design run or by the merge.**

---

## 15. What this design does not know

- **How fast the judge loop is in practice.** No loop of this kind has run. The first mod that uses it gives the
  count of rounds for each line item, the seconds from a refusal to the next verdict, and the tokens of each round.
- **Whether a forked judge catches what a cold judge catches.** UNMEASURED. The measure: the planted cases of a
  calibrated brief, run through forks and through cold starts.
- **The refusal rate of a fresh validation on a mod.** The 16% to 25% is from pipeline code.
- **How much a reload inside the unit loses.** The records are designed to be enough; the first reloads will show.
  The measure: the count of acts that a new segment repeats (a check run again that the last segment had recorded).
- **Whether a fork's read keeps the cache alive for the next fork.** The provider's documentation says a cache hit
  renews the life. Not measured here. The measure: two forks 50 minutes apart, then a third 50 minutes later.
- **The staging time that a kept game saves.** UNMEASURED today.
- **Whether a judge can use the bridge's looking tools beside a run that holds the game's lock.** UNMEASURED. The
  judge is in its own unit (§6), so it is not in the holder's process tree. The first live look will show whether the
  bridge serves a reader beside the holder; if it does not, the program takes every capture and state read for the
  judge.
- **Whether the judge's unit can be kept from reading the builder's clone on this machine.** UNMEASURED. Without it,
  the room closes the ways in by what it holds, and a judge that goes outside the room by a full path is not stopped.
- **How the bridge reads which build the game has loaded.** The on-disk identity exists (`build_match.py identity`).
  The loaded identity may need a new bridge read; the cheap form compares the game's load time with the deploy time.
- **Whether a judge's session can go on as the fixer with a clone added as a second working folder.** Assumed from
  the CLI's `--add-dir` flag; not run. If it cannot, the fixer is a fresh session in a clone that gets the sealed
  refusal as its brief: the same findings, without the judge's own context.
- **Whether the bridge refuses a driving call from a process that does not hold the game's lock.** UNMEASURED. The
  scene fingerprint at the start and the end of a look is the check that does not depend on it.
- **The cost of calibrating the brief of each new kind of look** (its planted good and bad cases, through forks).
  UNMEASURED. The look at the live game cannot start a fix before it.
- **How well a judge fills the key of a fault.** Stop 2 compares keys. Two judges can class one fault differently
  ("overlap" and "cannot be read"). The calibration cases of a look's brief must hold pairs of that kind; stop 3
  reads no key and covers the miss.
- **How many reloads lose the builder's "negative space"** (where it looked and found nothing). A reload keeps what
  was written; what was not written is lost, as at a stage boundary today, but now at a moment that the run chooses.
