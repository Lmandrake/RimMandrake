# Work order for Monolith, to Dec 31 2026

**Now: job 9, MASS_AND_STRENGTH, in `infrastructure/agents/MONOLITH_JOB_9.md`. Start part A at once; part B waits for a line of the Conductor in `MONOLITH_REPORT.md`.** Jobs 6 to 8 (`infrastructure/agents/MONOLITH_JOBS_6_TO_8.md`): finish 6 and 7 as you were told, and start nothing new in them. Jobs 1 to 5 are done. The text of job 1 and the hold below stay as history; chunks 4 and 5 are off hold.

Job 1 (done): `infrastructure/agents/MONOLITH_BALANCE_JOB.md`. Start it as soon as steps 1 to 3 of the Conductor's second answer in `MONOLITH_REPORT.md` are done.

**The list of chunks below is on hold.** Take none of it until he or the Conductor says so on this page. Push work that is already made to a branch.

## How we talk
- Nobody connects in to Monolith. Monolith pulls this repository and HanSolo, works in its own clones, and pushes. It may connect out to Archmagi.
- Pull this page at the start of each chunk: the Conductor changes it here. Report by a commit to `infrastructure/agents/MONOLITH_REPORT.md`: the chunk, its state, the commits, what is not tested, what you need.
- Take the account from `python3 ~/dev/MandrakeWorkflows/augur/bin/accounts.py`. Read no sign-in file. Drawing never moves to Monolith: write what art a mod needs in its `ART_WANTED` page.
- Monolith runs no game. Compile, run the unit tests and the def checks. Say "not seen in the game" for the rest; a game on Archmagi, Guardian or Nomad proves it later.

## Read first
`CLAUDE.md` of HanSolo, `src/RimMandrake/rimflow/roles/conductor_cards/hansolo.md` here, then `design/truestore/INDEX.md`. Where a concept page and the Truestore differ, the Truestore wins. A run today moves dead design pages into git history, and the Truestore pages of the Forge, the Scald and the ship change today: pull before each chunk.

## What changed at 2:50 PM PST on Dec 28
The user: "I'm a little worried that without finished factions, equipment lists, or even all the furniture and turrets and such i nthe game, this is going to be some kind of "early look" that teaches us little... do you know what you're trying to settle by building this so early?" He is right. The first form of this page asked for first builds of the War Lab, the Gate, the Reclamation and the ship. **Build none of the four now.** They wait until chunks 1 to 3 stand, because a dungeon made of stand-ins settles nothing. If you had started one, push what you have to a branch and stop.

## The chunks, in this order of worth
Every chunk names the question that it settles. A people is one of the 13 with a page in HanSolo `concepts/Factions/kit/`.

1. **The peoples as they fight and dress.** Settles: can a player tell each people at a glance, and is its gear its own? The kit pages and `proposed_kinds_a.json` and `proposed_kinds_b.json` were written on Dec 24 and are not mod code. First compare each line with the Factions mod of today (`runs/Factions-20261223T230032Z/mod`), the Arms mod 0.4.1, and the weapon rulings in `design/truestore/technology_and_arms.md`, because much moved since. Then build what is still missing: person kinds, weapon and clothes tags, traders, visitors, raid groups. Prove it offline with `measure_kit.py`, before and after. The nine choices in `QUESTIONS_KIT_A.md` and `QUESTIONS_KIT_B.md` have not been answered: build the pick marked there, each as one table row that a word of the user can change. An agent on Archmagi may carry a small fix batch of the Factions mod: work on a branch, and name each file in `MONOLITH_REPORT.md` before you land it.
2. **What each people builds with.** Settles: what is really missing before any town, ruin or dungeon can be real? One table for each people: turrets, walls, doors, lights, beds, tables, power, storage, workshop, grave, holy thing. For each: the def that exists today in our mods, or MISSING. The turret of each people is RULED in `design/truestore/factions.md` ("Ion emplacements are the Empire's" and the lines after it). Do the same for the Rakatan things that the War Lab, the Spire and the ruins need. Then write the missing defs with real numbers and costs, on a plain stand-in picture, and list the wanted pictures in one `ART_WANTED.md`, the most used first. The art line on Archmagi draws them.
3. **The towns.** Settles: can a player know whose town it is before reading a sign? `concepts/FactionHomes/DEEP_PASS.md` has the design. Write `BUILD_PLAN.md` and `BARS.md`, then the programs that lay out a town from the tables of chunk 2. Use only things that exist.
4. **Each mod against the Truestore.** Settles: which finished mods do not do what the user ruled? For every built mod: one page `concepts/<mod>/TRUTH_CHECK.md` in HanSolo: the rule and its line, the code and its line, and agrees, differs or missing. Quote both sides. A PROPOSED line is no fault. Change no code of a mod that has a live builder; a clear fault in another mod is fixed with its test. This chunk can run beside all the others.
5. **Story to Ground, steps 1 to 7 of its `BUILD_PLAN.md`.** Settles: can a written scene become ground that a stranger reads correctly? It is a set of tools and works with things of the plain game, so it does not wait for chunks 1 to 3.
6. **Your own leftovers of Dec 27.** They are the three open bullets of `infrastructure/state/handoffs/MONOLITH_HANDOFF_202612280803.md`, part "What is half-done", and its part "What the owner should see". Make the live checks in each mod's `LANDER.md` run by one command each on a game of Archmagi or Guardian.
7. **Only if the account is still rich: clean design pages, no code.** For the War Lab, the Gate, the Reclamation and the ship: write `concepts/<mod>/DESIGN_NOW.md`, only what is true today, from the Truestore and the user's newest words in `ANSWERS.md`, with the source of each line. Files marked VOID, changed or REPLACED on Dec 28: `SpireAndWarLab` 10 of 12, `ShipsWill` 7 of 8, `TheGate` 4 of 9. End each page with the list of things of chunk 2 that the place needs.

Commit and push each finished step, because the account ends on Dec 31 at an hour that is not known.
