# The lore exam of Monolith (job 2, part 1)

Monolith's adversarial exam of `./lore`, by `infrastructure/agents/MONOLITH_LORE_JOB.md` part 1. Codex on Archmagi reads this
folder and mends the database; Monolith writes only here.

## Files

- `FAULTS.jsonl`: each fault of `./lore` that a third agent verified in the sources, WRONG first, then MISSED. Fields: the
  question, its kind, what `./lore` printed (the first 1,500 characters), what a worker took from it, the true answer with its
  status, its source line and exact words, whether the fact stands in a source that `./lore` reads, and the likely cause.
- `EXAM.jsonl`: every graded question with its final grade. The grades: RIGHT; WRONG (a worker would believe a false thing);
  MISSED (the fact exists and was not shown); COULD NOT LOOK; FAULTY_QUESTION (the verifier found the writer's answer wrong or
  the question ambiguous: no fault of `./lore`); RIGHT_LINE_SHOWN_MISREAD (the right line was printed and the answering agent
  misread it: no fault of `./lore`); SOURCES_CONFLICT (the user's own words disagree; see `CONFLICTS.jsonl`).
- `CONFLICTS.jsonl`: where his own dated words disagree, with both quotes. Not decided here.

## How the exam is made

- 37 blind writers (Sonnet). Each saw one source: a group of Truestore pages, or a stretch of about 185 records of
  `design/truestore/his_words/words.jsonl`. They never saw `./lore` output or its code. Every Truestore page and every
  record of his words was given to a writer. Kinds: other names, misspellings, descriptions with no shared word, newer over
  older, false premises, nobody said, things easy to confuse, two facts, numbers, order, PROPOSED that is not ruled.
- One fifth of the questions, chosen by a hash of the question id, are held back outside git on Monolith. They are run once
  the line `RIMMANDRAKE_QUIZ_THE_LORE_DATABASE_ADVERSARIALLY_AND_MEND_ITS_ANSWERS` is closed, so that nobody could mend
  against them. Only their count is said.
- A blind answerer (Sonnet) saw only the question and what `./lore` printed, and wrote what a worker would take from it.
- A grader (Opus) held that answer against the writer's true answer.
- A verifier (Opus) checked each WRONG, MISSED and doubted question in the sources: his newest dated words, then the page
  and its source, then the built game.

- Round 2 (260 questions, 215 asked) had 10 more blind writers on the mods' shipped defs: the label and description of
  each def with a description of over 60 characters, from `src/*/*/**/Defs`.

## EXAM_RUNS

- 2026-12-28, Monolith: all exam questions asked of the lore file built on Monolith from `0a2f994d2f9`
  (`/Users/mandrake/rm/lore/lore.6.sqlite`). A fault found here may already be mended in a later commit: ask again first.
- 2026-12-28, Monolith, round 2: the 215 game-text questions, against the same lore file (`0a2f994d2f9`).
