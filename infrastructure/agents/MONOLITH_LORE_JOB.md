# Monolith, job 2: examine the lore database, then hold every built mod against it

The user, Dec 28 2026, 5:55 PM PST: "Go ahead and adversarially quiz that lore database using Codex or Gemini. When it gets wrong answers, verify the right answer, then correct it. We need it to be strong and reliable." And one minute later: "Monolith has a LOT of capacity for any work that needs doing. You could use it to build that Lore database and test it too".

Start now, beside the balance job, as detached workers of your own. The database is built: `./lore <question or name>`. Codex on Archmagi quizzes it too, and mends it. You are the second examiner, with another mind and with far more questions. Your accounts end on Dec 31, so push each finished batch.

## Who writes what

- **Codex on Archmagi is the only one that changes the database** (`design/truestore/`, `src/RimMandrake/Utils/lore*.py`) while its line `RIMMANDRAKE_QUIZ_THE_LORE_DATABASE_ADVERSARIALLY_AND_MEND_ITS_ANSWERS` is open. Two writers would undo each other. When that line is closed, you may mend too.
- You write only the folder `infrastructure/state/facts/lore_exam/`. Codex reads it there.

## Part 1: the exam

1. Read `design/specs/2026-12-28-lore-database/boundary.md`, then run `./lore status` and `./lore score`. No Mac has run `./lore` before. If it does not start there, mend only what the Mac needs, with a test, and land that at once; say so in `MONOLITH_REPORT.md`.
2. Writers of questions are blind: each sees one Truestore page, or a stretch of `design/truestore/his_words/words.jsonl`, or a mod's defs and shipped texts; never an answer of `./lore` and never its code. Cover every page and every ruling of his words. Aim at 1,000 questions or more, each with its true answer, the source line and the date.
3. Attack hard: other names, misspellings and dictation errors; descriptions that share no word with the page; an old ruling that a newer one beat; false premises; things that nobody has said; things easy to confuse (Archon, the war mind of the Spire, the frozen war mind of the War Lab); facts of two pages; exact numbers and the order of events; PROPOSED lines that must not read as his ruling.
4. A second agent sees only the question and what `./lore` prints, and writes the answer that a worker would take from it. Grade: RIGHT, WRONG (a worker would believe a false thing), MISSED (the fact exists and is not shown), COULD NOT LOOK. Keep a faulty question apart from a fault of `./lore`.
5. For each WRONG or MISSED, a third agent verifies the true answer in the sources: his newest dated words, then the source of the page, then the built game. Write it in `FAULTS.jsonl`: question, what was printed, the true answer, its source line, the likely cause. Push every 100 questions, WRONG first.
6. Keep one fifth of your questions back in `HELD_BACK.jsonl` on Monolith, outside git, and say only their count. When the line of Codex is closed, run them. That score is the honest one, because nobody could mend against it. Write it in `MONOLITH_REPORT.md`.

## Part 2: each built mod against the lore

This is chunk 4 of `MONOLITH_WORK_ORDER.md`, and it is started again. For every built mod write one page `concepts/<mod>/TRUTH_CHECK.md` in HanSolo: the rule with its line, the code with its line, and one of agrees, differs, missing. Find the rules by asking `./lore`, which tests it in real use; a rule that you find on a page and that `./lore` did not show goes in `FAULTS.jsonl` too. A PROPOSED line is no fault. Change no mod: list the clear faults, worst first, for its builder. The other chunks of the work order stay stopped.

## How we talk

Report in `MONOLITH_REPORT.md` as before: when part 1 starts, at each 250 questions (counts of the four grades), and at the end. A place where the user's own words conflict goes under the heading FOR THE USER with both dated quotes; do not decide it.
