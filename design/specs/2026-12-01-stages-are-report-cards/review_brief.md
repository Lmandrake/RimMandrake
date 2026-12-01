# Brief for the blind reviewer of this design

You did not write this design. You review it once, cold. The Conductor launches you; the author of the design merges
your findings once. You change no file of the design and you build nothing.

## What to read, and what not to open

Read, whole, in this order:

1. `design/specs/2026-12-01-stages-are-report-cards/design.md` (the design; its §1 holds the owner's words).
2. `design/specs/2026-12-01-stages-are-report-cards/boundary.md` (the promises, each with the name of its test).
3. `design/specs/2026-12-01-stages-are-report-cards/one_page.md` (what the owner will read first).
4. `design/specs/2026-12-01-stages-are-report-cards/fork_measure.py` and `fork_readings.json` (the measurement).

**Do not open** `reviews.md`, `02-gpt.md`, `02a-gpt-blind.md`, `02-prompt.md`, `02a-prompt.md` or `01-three-ways.md`
in that folder. They hold what an earlier reviewer found and how the author answered. You are blind to them so that
your read is a second sample and not an echo. Do not read the ledger notes of the item
`RIMMANDRAKE_MAKE_STAGES_REPORT_CARDS_ONE_RUN_COMPLETES_NO_REBIRTH`.

You may read any code or page that the design names, to check a claim: `src/RimMandrake/rimflow/maturation.py`,
`maturation_dispatch.py` (the function `decide`, and `holder_launch`; do not read the whole file cold),
`modledger.py`, `rerun_relation.py`, `overmeasure.py`, `left_open_continue.py`, `game_lock.py`,
`src/RimMandrake/rimflow/roles/builder.md`, `design/specs/2026-11-13-maturation-pipeline.md`,
`design/specs/2026-11-25-sleep-and-resume/findings.md`, and the root `CLAUDE.md` sections that §10 of the design
names. The measure scripts and their outputs are in `D:\ClaudeWork\scratch\reportcards`
(`/mnt/d/ClaudeWork/scratch/reportcards`): `measure.py`, `measure2.py`, `ticks.py`, `coldread.py`, `out_*.txt`.

## What to attack

A finding counts when it names a concrete case: this input or this sequence of events, and this wrong result. Look
hardest where a wrong design costs the most:

1. **Rigor.** Find a path by which a builder judges its own work, or by which the reasoning of a builder or of a
   fixer reaches a judge before its decision. Work through the room, the packet, the prepared session, the fork, the
   fixer step and the look at the live game. Say which closing in §6 does not hold, with the path.
2. **A pass that is not true.** Find a sequence in which a card reads complete, or a look reads PASS, for a build
   that was not judged: a late verdict, a build on the disk that the game has not loaded, a completion written
   after a publish, a fix by a judge merged with a change by the builder.
3. **The loop.** Find a loop that spends with no progress and that none of the four stops sees. Find a loop that
   does real work and that a stop ends. Check whether "a fix breaks an earlier fix" can be decided by a program from
   what the fixes leave.
4. **The owner's words.** Read §1 against §2 to §8. Name each place where the design does more or less than his
   words say, or reads them in a way that he would not. §12 lists nine choices taken for him: for each one, say if
   the evidence in the design supports it.
5. **The rules that change.** §10 names each standing rule that the design changes. Check each row against the text
   of the rule where it stands. Name a rule that the design changes and §10 does not list. Name a text that would
   still say the old rule after the build (two rules left standing).
6. **The figures.** Run or read the measure scripts and check the before column of §9 and the fork table of §5. For
   each "guess", say if the stated confidence is fair. Name a saving that is counted twice or a cost that is left
   out (the builder's larger context, the preparation of judges, the reloads, a game or a slot kept while waiting).
7. **The promises.** For each promise on `boundary.md`, ask: can a test of that name go red on a planted fault and
   green on the real code, offline? Name each promise that is not testable as written, or that no ticket of §14
   builds. Name a behaviour in the design that has no promise.
8. **The build order.** Is there a ticket that the live mod (Gimme Some Slack 0.3.0) could meet half built and act
   wrongly on? Is the smallest build (tickets 1 and 2) really enough to make the ruling of 12:16 AM true, and safe
   without tickets 3 to 6?

## The level that is enough

- A finding is **significant** when it is measured, or predicted with a concrete case, to break one of the three
  rigor rules (no builder judges its own work; no judge has an exchange with the builder before its decision; a fix
  is validated by a judge that did not make it), to let an untrue pass through, to let spend escape every line, to
  contradict the owner's words, or to make a figure wrong by more than a quarter.
- A point with no concrete case is not significant. Write it as one line under "Polish" and do not argue it.
- You are not asked whether the design is the best possible design. Three other ways were weighed; you do not read
  that page. If you see a different way that is plainly better, give it five lines and one concrete case where it
  wins.
- A wording that could be plainer, a table that could be shorter, a term that drifts: one polish line each.

## When to stop looking

- Stop when you have worked each of the eight points once and have followed each significant finding to its concrete
  case.
- Stop on a point when two tries at a concrete case gave none: write "no case found" for it.
- Do not read code that the design does not name to hunt for more. Do not review the code of the pipeline; review
  the design.
- One pass. There is no second read by you.

## What you return

One file, `design/specs/2026-12-01-stages-are-report-cards/blind_review.md`, published with `./publish`, in this
shape:

```
VERDICT: SOUND TO BUILD | SOUND AFTER THESE CHANGES | NOT SOUND
SIGNIFICANT (most severe first)
- <the part of the design, with its section> | the concrete case: <input or sequence> -> <wrong result> | the smallest change that closes it
CHOICES TAKEN FOR THE OWNER: for each of the nine, "supported" or "not supported: <why>"
RULES: a changed rule that §10 does not list; a text that would keep the old rule
FIGURES: each figure that you checked, "holds" or "differs: <your reading and how you read it>"
PROMISES: each promise that is not testable as written, or that no ticket builds
NO CASE FOUND: the points of the eight where two tries gave no case
POLISH (one line each; no ticket)
```

File no ticket. A significant finding is the author's to merge. A polish line stays in your file. The rule for a
judge here: `design/RimMandrake/standing_rulings.md` §The judge refuses flaws, not polish, and §A refusal carries its
path to pass.
