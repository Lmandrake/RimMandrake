# Work order for Monolith, to Dec 31 2026

The user's words, Dec 28 2026: "it can safely ssh out to Archmagi and chat through the repo just fine. So what kinds of work could we give it to help out? Those accounts it has access to reset at the end of the month, so we have time to benefit from them. [...] Give it some big, tasty chunks of work if you can that are mostly independent."

## How we talk
- Nobody connects in to Monolith. Monolith pulls this repository and HanSolo, works in its own clones, and pushes. It may connect out to Archmagi.
- Pull this page at the start of each chunk: the Conductor changes it here. Report by a commit to `infrastructure/agents/MONOLITH_REPORT.md`: the chunk, its state, the commits, what is not tested, what you need.
- Take the account from `python3 ~/dev/MandrakeWorkflows/augur/bin/accounts.py`. Read no sign-in file. Drawing never moves to Monolith: write what art a mod needs in its `ART_WANTED` page.
- Monolith runs no game. Compile, run the unit tests and the def checks. Say "not seen in the game" for the rest; a game on Archmagi, Guardian or Nomad proves it later.

## Read first
`CLAUDE.md` of HanSolo, `src/RimMandrake/rimflow/roles/conductor_cards/hansolo.md` here, then `design/truestore/INDEX.md`. Where a concept page and the Truestore differ, the Truestore wins. A run today moves dead design pages into git history, and the Truestore pages of the Forge, the Scald and the ship change today: pull before each chunk.

## The chunks: one agent for each, all may run side by side
1. **Story to Ground, first build.** `concepts/StoryToGround` of HanSolo (`BUILD_PLAN.md`, `BARS.md`). It turns a written story into a place on a map. No other mod waits in its way.
2. **The War Lab, first build, without the Spire.** `concepts/SpireAndWarLab` (`BUILD_PLAN.md`, `DESTROY_THE_WARLAB.md`). Leave out the tower: its inside is in talk with the user today. The war mind in the War Lab is frozen and asleep, and is not the war mind of the Spire.
3. **The Gate, first build.** `concepts/TheGate` (`BUILD_PLAN.md`, `BARS.md`). Leave out how the magnetic spire is won in the tower.
4. **The Reclamation: the build plan, then the first build.** `concepts/TheReclamation` has a design and answers, and no plan or bars. Write both from them, in the form of `concepts/TheGate`.
5. **The ship: one plan out of two concepts, then the first build.** `concepts/ShipRestoration/START.md` and `ANSWERS.md` say what the ship is. `concepts/ShipsWill` holds much that he struck out on Dec 24: use only what still stands.
6. **Each mod against the Truestore.** For every built mod: does the code do what the Truestore page says is RULED? One page for each mod in HanSolo `concepts/<mod>/TRUTH_CHECK.md`: the rule and its line, the code and its line, and agrees, differs or missing. Quote both sides. A PROPOSED line is no fault. Change no code of a mod that has a live builder; a clear fault in another mod is fixed with its test.
7. **Your own leftovers of Dec 27.** They are the three open bullets of `infrastructure/state/handoffs/MONOLITH_HANDOFF_202612280803.md` ("What is half-done") and its part "What the owner should see". (a) `HANSOLO_19_PASSES_LIVE_CHECKS`: the 19 mods stand in `/Users/mandrake/ClaudeWork/rimmandrake/monolith-fix/REBASE_PROGRESS.md`; make the live checks in each mod's `LANDER.md` run by one command each, so that a game here can run them with no staging by hand. (b) The board of the Cauldron walk scene in that handoff stands 23.1 cells from a station, against a limit of 15: move the board in the staging script. (c) `HANSOLO_MONOLITH_STALE_RUN_EDITS`: compare the 124 files under `/Users/mandrake/dev/HanSolo/runs` with origin/main, by the method in that bullet.

Order if the account runs short: 1, 2, 3, 6, 7, 5, 4. Commit and push each finished step, because the account ends on Dec 31 at an hour that is not known.
