# BOUNDARY (DRAFT): how HanSolo runs learn between runs, Design Version 0.1.0

Status: a draft. No code is built yet. This page is named `boundary_draft.md` because its code and tests belong to
the HanSolo repo, and `src/RimMandrake/Utils/boundary_check.py` checks only pages whose tests are in RimMandrake. When
the build starts, the builder moves this page to `~/hansolo/design/specs/` as its `boundary.md`. The code goes in the HanSolo repo (`~/hansolo`, `git@github.com:Lmandrake/HanSolo.git`),
under `harness/`, and each promise below is owed a test of the same name in `harness/selftest_recall.py`.
Line: `RIMMANDRAKE_ASSESS_WHOLEGAME_ORCHESTRATOR_AND_LEARNING_LOOP`, 2026-12-19. The evidence is `assessment.md` beside
this page: the WholeGame run made four wrong decisions on 12-19 that were already written down as prose, and no
program stopped any of them.

## The idea in two lines

- A lesson that a program can decide becomes a **checker**: a gate, hook or watch rule that goes red when the lesson is
  broken. Once a lesson has a checker, the lesson leaves the recall store's reading section.
- A lesson that no program can decide stays in a small **recall store**. The new run's `CLAUDE.md` carries the store,
  so the run does not have to choose to read it.

The recall list stays short by curation, not by a size cap: every checker that is built takes its lesson off the list.

## What exists, and what this design reuses

| Exists | Where | Used here for |
|---|---|---|
| One file per lesson, with refusal of a near-twin (TF-IDF, 0.35) and `--merge` / `--distinct` | `src/RimMandrake/Utils/lessons.py`, also in the frozen tools snapshot `$HANSOLO_RM_TOOLS` | the recall store's filing and twin refusal. Measured on 2026-12-19: with `LESSONS_ROOT` set to another folder, `add` files the lesson there and refuses a reworded twin (rc 2) |
| A gate at the DONE door, which moves a refused DONE aside and writes the reason to `inbox/` | `harness/fix_batch.py gate`, called by `harness/solo_loop.sh` | the pattern of the lesson gate (the promise an-unfiled-lesson-holds-the-done-door) |
| A copy of `field_guide/` into each new run | `harness/new_run.sh` | where the rendered recall goes (the promise the-recall-is-in-the-new-runs-claude-md) |
| Per-run `.claude/settings.json`, written by `new_run.sh`, with `"hooks": {}` | every run folder (49 runs) | the place for the lock hook (the checker no-drive-without-the-lock) |
| The door to the game lock, which every run calls | `harness/hs_game_lock.py` | the lock history (the checker lock-history) |
| The fleet view that the orchestrator reads at each check | `harness/fleet.py` | the watch rules (the checkers wait-while-free and expensive-idle-wake) |
| Harness lessons, 168 lines | `~/hansolo/LESSONS.md` | the first content of the store. Today no run reads this file: `run_CLAUDE.md` does not name it and `new_run.sh` does not copy it |
| Run memory: 4,071 lines of `NOTES.md` across 40 runs, 3 of them tagged as lessons | `runs/*/NOTES.md` | the source that the lesson gate reads |

## The recall store

- Folder: `~/hansolo/recall/`, one file per lesson, committed in the HanSolo repo. `harness/recall.py add` wraps
  `lessons.py add`, with `LESSONS_ROOT` pointed at the store, so that twin refusal is not built a second time.
  `lessons.py` puts its files under `<root>/infrastructure/state/lessons/`. A one-line `LESSONS_DIR` override in
  `lessons.py` would give the plain folder. The override is a change in RimMandrake, and the override is optional.
- Each lesson ends with three footer lines that `recall.py` writes:
  - `scope: all | builder | review | orchestrator | mod:<Name> | game:<Name>`
  - `checker: <harness file>::<test or rule name> | none, <why no program can decide it>`
  - `seen: <count of runs that filed it>` (`--merge` of a twin adds one)
- A lesson carries its evidence: the run folder and a file and line, or a metric with its value. A lesson with no
  evidence is refused at `add`.

## The checkers that this assessment owes

Each checker comes from a wrong decision in `assessment.md`, which also gives its cost.

- **lock-history.** `hs_game_lock.py` appends one JSON line for each claim, wait, release and refusal to
  `~/hansolo/state/locks.jsonl`: the time, the game, the label, the verb and the exit. Danger: the idle game-hours on 12-19
  could not be measured (`assessment.md` §2). The lock history is not a gate. The lock history is the reading that wait-while-free needs.
- **wait-while-free.** A `fleet.py` rule `WAIT_WHILE_FREE` reads the lock history. The rule fires when a run has
  waited on one game for more than 60 minutes while another game was free for that whole time. The rule then writes one
  note to the orchestrator's `inbox/`, which names the run, the held game and the free games. The orchestrator answers
  by changing the run's `GAMES.md`.
  - Danger: ExplosiveKnockback waited about 4.6 hours with one bar left while Steve1 and Steve3 were free.
  - Why 60 minutes: the game rounds of the Conductor's steward chain (a RimMandrake helper running fix passes and reviews of five mods) were 30 to 45 minutes (lock etiquette in `GAMES.md`), so one normal round does
    not fire the rule.
  - The rule ends no work.
- **no-drive-without-the-lock.** The settings that `new_run.sh` writes get a `PreToolUse` hook,
  `harness/hooks/lock_guard.py`. The hook refuses a Bash command that drives a game (the bridge client, `game_instance.py`,
  a deploy into a game folder) when the lock history or `hs_game_lock.py query` shows that the game is held by another label. The
  refusal names the holder and says `claim` first.
  - Danger: on 12-19 at 5:36 PM, FirstLanding drove ArchBig for two minutes while Arms held it.
  - The repair now in force is prose in `GAMES.md` and a refusal in FirstLanding's own tools only.
- **expensive-idle-wake.** A `fleet.py` rule `EXPENSIVE_IDLE_WAKE` reads every run's `metrics/*.jsonl`. The rule fires
  on a `result` row with 5 turns or fewer whose cache write is more than half of the context.
  - Danger: two such wakes in ExplosiveKnockback cost 1,921,788 weighted_v2 and did nothing.
  - The cause is a background waiter that outlives the 1-hour prompt cache.
  - The harness repair beside it: `harness/wait_lock.sh`, the one waiter that the harness offers to runs. The waiter ends within 55 minutes and
    says "still held", so the wake reads the cache instead of writing it again. 55 minutes guards the cache's 1-hour
    life, and nothing else.
- **ready-walk-needs-a-review.** `harness/for_him_check.py` reads the orchestrator's
  `outbox/FOR_HIM.md`. Each walk listed as ready must name a review run that has a `DONE`. The orchestrator marks a walk with no such
  run "first look". The orchestrator's session end (`solo_loop.sh`) runs the check. A fault goes to the
  orchestrator's `inbox/` and refuses nothing (a fault of form).
  - Danger: ArmsReview001 failed 7 of the 10 bars that the builder had called passing.
- **No checker, recall only.** "Numbers that set the whole game are the owner's intent; a coherence line measures and
  shows them, and does not set them." No program can tell such a commission from an ordinary one, so the lesson has
  `checker: none, the scope of a commission is judgement`. This lesson is the first `orchestrator` lesson in the store.

## ACCEPTS (the only inputs this is built for)

- **a-lesson-text.** One paragraph with its evidence, given to `recall.py add` by a run, the orchestrator or a person.
- **a-run-folder.** A HanSolo run folder with `NOTES.md` and `metrics/`, given to `recall.py gate` and `fleet.py`.
- **a-new-run.** `new_run.sh <Concept> <Game...> [--kind]`: the run's kind and concept choose the scope.

## DOES NOT SURVIVE (not promised)

- **a-lesson-never-written-down.** A lesson that a run learned but did not write as `LESSON:` in `NOTES.md` and did not
  file is not found. No reader of transcripts is part of 0.1.0.
- **a-lesson-on-the-other-machine.** SteveDesktop runs reach the store only through the HanSolo repo's sync. A lesson
  filed there reaches a new run on Archmagi only after the next sync.
- **the-quality-of-a-lesson.** Twin refusal stops a repeat. Twin refusal does not stop a wrong lesson. A wrong lesson is
  deleted outright (`CLAUDE.md` §Correctness outranks seat ownership).

## PROMISES (each one is owed a test of the same name in `harness/selftest_recall.py`)

- **a-lesson-without-evidence-is-refused.** `recall.py add` exits 2 on a text that names no run folder, file or
  metric value, and the refusal says what to add.
- **a-twin-is-merged-not-filed-again.** `recall.py add` on a near-twin of a stored lesson files no new file. With
  `--merge` it adds the text and raises `seen:` by one. With `--distinct "<why>"` it files a new lesson with the reason.
- **an-unfiled-lesson-holds-the-done-door.** `recall.py gate <run>` gives DONE the same treatment that
  `fix_batch.py gate` gives it. When `NOTES.md` has a line starting `LESSON:` with no stored twin, DONE moves to
  `outbox/DONE_REFUSED_<ts>.md`, and `inbox/` lists the lines to file. A gate that could not read `NOTES.md` also refuses DONE. `solo_loop.sh` calls
  it beside `fix_batch.py gate`. The gate makes the wrap-up a script, not a request.
- **the-recall-is-in-the-new-runs-claude-md.** `new_run.sh` writes a section `## Recall` into the run's `CLAUDE.md`.
  The section holds every stored lesson whose scope matches the run and whose checker is `none`, one line each, with
  its evidence path. The section then holds one line per checker-backed lesson: the checker's name only. `new_run.sh` prints the
  section's size in tokens.
- **a-lesson-with-a-checker-leaves-the-reading-list.** When a lesson's footer names a checker that exists, the recall
  section gives the lesson one line with the checker's name and no body. A checker path that does not exist reads `CHECKER MISSING` on that
  line and keeps the body.
- **a-twice-learned-lesson-owes-a-checker.** The test `selftest_recall.py::every-twice-learned-lesson-has-a-checker-or-a-reason`
  runs over the real store. The test goes red for each lesson with `seen:` 2 or more whose `checker:` is `none` with no
  reason. A lesson that two runs learned separately is the evidence that prose did not carry it.
- **each-checker-goes-red-on-its-12-19-case.** Each of the five checkers above has a test that replays its case from
  `assessment.md` as a fixture, and the test goes red. The cases are: a lock wait while another game is free; a drive
  without the lock; a wake of 3 turns that writes 230,000 cache tokens; a ready walk with no review. Each test also has
  a stays-green case: a 40-minute wait, a drive by the holder, a wake that reads its cache, and a walk with a `DONE`
  review.

## Enforcement

- Enforced by: `harness/selftest_recall.py` (every promise above), run with the harness selftests listed in `SETUP.md` step 5.
- The orchestrator's own rules (`HOW_I_RUN_IT.md`) stay prose until a lesson with `seen: 2` makes the test a-twice-learned-lesson-owes-a-checker go red.
  Enforcement: none until then, because one run's judgement is not yet a pattern.

## Spend, and how to tell whether the loop works

- The recall section costs every call of every run, as cache reads. At 2,000 tokens it costs Fable 5.2 0.05 weighted_v2
  per token per call. For a session of 500 calls that is 50,000, against the 1,921,788 of the one fault that expensive-idle-wake
  prevents. [guess ~80%: that the section stays under 2,000 tokens once the 12-17 harness lessons that have checkers
  leave the body]
- The reading that judges the loop: for each harness week, the count of `fleet.py` firings of wait-while-free, no-drive-without-the-lock, expensive-idle-wake and ready-walk-needs-a-review, and the count of
  reds of a-twice-learned-lesson-owes-a-checker. Firings that fall from one week to the next while runs keep starting show that the lessons carried. A rise
  shows a checker that is not yet a gate.

## Next

- `NEXT:` Build lock-history and expensive-idle-wake first: they are the cheapest and have the largest measured cost behind them. Then the recall store and its four first promises,
  seeded from `~/hansolo/LESSONS.md` and the lesson lines of WholeGame's `NOTES.md`. Then no-drive-without-the-lock, then wait-while-free and ready-walk-needs-a-review.
- `NEXT:` The orchestrator moves ExplosiveKnockback and WreckedMachines off Steve2 alone now. The move is a judgement for
  the orchestrator, and this page does not decide the move. Read-only on HanSolo: this run wrote nothing there.
