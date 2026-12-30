# Monolith, jobs 6 to 8: work that uses the account before it ends on Dec 31 2026

The user, Dec 29 2026, 9:58 PM PST: "Are there any other big work items we can give to Monolith to tackle? It still has capacity to use up."

Start all three jobs now, side by side. The rules of work are those of `MONOLITH_NORMALIZATION_JOBS.md`, §How each job works: one detached loop for each job, `PROGRESS.md`, a push at least once an hour, a fresh Opus that attacks the result. Monolith runs no game, draws no picture and changes no mod on main. Work that is not pushed when the account ends is lost, so push early.

## Job 6, TRUTH_CHECK: does each finished mod do what the user ruled?

This job was chunk 4 of `MONOLITH_WORK_ORDER.md`, and it is off hold. No page of it exists yet.
- For each built mod, write `concepts/<mod>/TRUTH_CHECK.md` in HanSolo. Each row holds the rule and its Truestore line, the code and its line, and one verdict: agrees, differs or missing. Quote both sides.
- A line marked PROPOSED on a Truestore page is no fault.
- Take first the mods that wait for the user's walk (`WALKS_READY.md` lists them), because a fault found there saves the user a walk.
- Send each clear fault to the builder of that mod as a note in the `inbox/` of its run. Change no code of a mod with a live builder.
- End with one page, `concepts/WholeGame/truth_check/INDEX.md`: every mod, its counts, and the ten worst faults of the whole game.

## Job 7, CREATURE_SCALE_MENDS: creatures as large as they seem

Job 5 gathered the sizes and changed nothing. It measured that 203 of our 710 adults are drawn at under half their body size, and 117 at over twice it.
- For each creature outside the band, propose one mend: the draw size, the body size, or none because the oddness is meant. Read the creature's Truestore page first; what the page says of its size wins.
- Follow the mend through food, health, melee, meat and carrying, and show the numbers before and after.
- The giants are a centerpiece of the game: never shrink one to make a ratio tidy.
- Obey the user's answer of Dec 29 on blaster heat: resistance, never immunity.
- Put the patches on a HanSolo branch, `creature-scale-mends`, checked with `validate_patch.py`. Make one page that the user can look through, worst first, today's drawn size beside the proposed one and a vanilla human.
- The food per day of each creature goes to the biome work on Archmagi: name the file in `MONOLITH_REPORT.md` when it stands.

## Job 8, STORY_TO_GROUND: can a written scene become ground that a stranger reads correctly?

This job was chunk 5 of `MONOLITH_WORK_ORDER.md`, and it is off hold. Build steps 1 to 7 of `concepts/StoryToGround/BUILD_PLAN.md` in HanSolo, with things of the plain game. Compile, run the unit tests and the def checks. Say "not seen in the game" for the rest.

## Report

Write one milestone for each job in `MONOLITH_REPORT.md` at its start, at each large step and at its end. By noon PST on Dec 30, write there how much of the account is left, so that the Conductor can add or cut work.
