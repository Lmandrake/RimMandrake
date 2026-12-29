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

## Monolith has room for more: parts 3 and 4, side by side with the rest

The user, Dec 28 2026, 5:59 PM PST: "Monolith is only at 20% BTW". The Conductor reads it as 20% in use. If it means 20% left on the accounts, do part 1 only and say so in `MONOLITH_REPORT.md`.
Run parts 1 to 4 and the balance job at the same time, with as many detached workers as Monolith's memory and its accounts carry. The Claude accounts of Archmagi and Guardian are short until Wednesday noon, so each reading that Monolith does saves one there.

### Part 3: the text pass of every mod that rests

Each finished mod owes a fresh Claude reader for each text that a player reads, before the user walks the mod: `harness/text_pass.py` in HanSolo (its head explains it). Use the Claude reader of Monolith, not Gemini: a judge found 8 of 20 Gemini rewrites of descriptions worse on Dec 26.
- Take each mod that `python3 harness/next_step.py look` names NOT ACTIVE and whose builder is not at work. Leave alone FlowWorks, Ignition, Faces, ExpertOffers, SmallThings, SharedBiomeEngine, Factions, Watchers, Kept, MovingDunes, Buried, Abyss and WorkAnimations: they have a live run or a walk that waits.
- Claim the mod first (`next_step.py claim <Mod> fix --by Monolith --why "text pass"`; where that program runs only on Archmagi, over ssh there) and release it after.
- Run `text_pass.py check <run> --apply` in a fresh sparse clone, as the mended fan-out does. Texts in C# need a rebuild of the mod: list those mods for the builder when Monolith cannot build them. Commit and push each mod when it is done.

### Part 4: fix passes that need no game

`next_step.py look` also names the mods with review findings that nobody works on, for example JawaPeople with 15 findings. Claim one mod, read its findings, and close each finding that a program or a reading can prove, with its test red first. Write for each finding that needs a live look the one command that shows it, and leave it open. Never write DONE for a mod with an open finding. Land in the builder's own run folder, one commit for each mod.

Order when something must wait: part 1, part 3, part 2, part 4, then the balance job.

## The line of Codex is closed: Monolith is now the one writer of the lore database

Codex closed its line at 8:59 PM PST on Dec 28 2026 (`cef9a30b9488`; its last fresh set: 151 RIGHT, 0 WRONG, 2 MISSED of 153). From now on Monolith mends. Do these steps in order:

1. **Run the held-back questions now**, before any mend, on the newest main. Write the score in `MONOLITH_REPORT.md`.
2. **Ask the 52 verified faults of `FAULTS.jsonl` again.** Mend each one that still fails, WRONG first, with a regression test each.
3. **Put the shipped text of the absent mods in `design/truestore/names/game.jsonl`**: 638 described defs, among them all defs of 35 mod folders. Make a check that goes red when a shipped mod with described defs is absent, because each new mod opens this hole again.
4. **Make a long question print a short answer.** The Codex report measured a median of 13.3 s and about 110,000 characters in its last fresh set. A worker that asks pays for each character. Print the lines that answer first, then a count of the rest and the command that prints it. The danger to guard: a cut must never hide a newer word of the user or an OPEN mark (11 of your 52 faults were a quote cut before its answer).
5. **Mend misspellings** (8 of your 52 faults, for example "keal hoyst"): try the near names before the answer "nothing".

Close with a fresh blind set, and report RIGHT, WRONG, MISSED, the median time and the median length.
