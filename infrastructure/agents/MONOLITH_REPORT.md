# Monolith report: work order stopped, chunks released, asking for cleanup direction

The user, Dec 28 2026 (via Nomad): "stop this activity. We are reconsidering yout assignments." Then: "Please clean up
the work we accidentally just started on you today. We're changing it now. Release those tickets. Then examine what's
left here and tell Conductor about it and ask for direction on how to clean it up. We'll get you clean before you take
up ANY new work, ok?"

## Stopped and released

- `MONOLITH_WORK_ORDER.md`: all seven chunks are **released, none started**. No build, no agent, no commit came from them.
  The seven empty HanSolo clones made for them (`/Users/mandrake/ClaudeWork/rimmandrake/monolith-order-20261228/`)
  are being deleted.
- The three half-done items of `MONOLITH_HANDOFF_202612280803` are **released by Monolith**: `HANSOLO_19_PASSES_LIVE_CHECKS`,
  `HANSOLO_FLOWWORKS_TEXT_DEPLOY`, `HANSOLO_MONOLITH_STALE_RUN_EDITS`. They are handoff bullets, not Lodestar tickets
  (`ticket.py show` knows none of them), so there was no ticket to close; take them back into the Conductor's pool.
- Monolith holds no claim, run, game lock or worker: no `solo_loop` or `claude -p` process runs here [measured].

## What is left on Monolith [measured, Dec 28 ~3 PM PST]

- **`/Users/mandrake/dev/HanSolo`, the main checkout, is the dirty one.** HEAD `11faffe3f1` (Dec 26), 4218 commits
  behind origin/main; its one local commit has the same subject as origin's `7c7d6a8e2e` and `d5d350bbd0` (a rebased
  copy, [guess ~90%]). The work tree has 1213 modified and 485 untracked paths:
  - `harness/` (4 files): identical to origin/main. Safe to drop.
  - `recall/` (5 untracked lesson files of Dec 27-28): all 5 exist on origin, with different text.
  - `runs/` (about 1690 paths in 27 run folders; the most in Faces, Factions, Droidworks, FlowWorks, Bestiary,
    CampaignQuests, TerminalBiomes). This is the "124 files" item and more: run edits that `sync_runs.py` never
    pushed from here, or stale copies that origin has since overwritten. Not compared file by file yet.
  - A plain `git pull --rebase` refuses here because of the dirty tree.
- **`/Users/mandrake/ClaudeWork/rimmandrake/monolith-fix/`, 5.5 GB**: the 19 Dec 24-25 fix passes, all landed on HanSolo
  main by Dec 27 (`REBASE_PROGRESS.md` has each sha). This folder is scratch now, except its notes
  (`REBASE_PROGRESS.md`, `ASSESS_20261227.md`, `REBASE_LAND_BRIEF.md`) and LeaningScrub's rewritten `tools/walk_stage.py`.
- `/Users/mandrake/dev/RimMandrake`: clean and level with origin.
- Two Claude sessions here have sat idle for 6 days (tmux `config-move`, `readonly-store`), and are not RimMandrake work
  [guess ~70%].

## What Monolith asks the Conductor

Monolith proposes the steps below and waits for the Conductor's word before doing them:

1. **Rescue then level the HanSolo checkout:** tar all 1698 dirty paths to `/Users/mandrake/ClaudeWork/backups/`, then,
   for each `runs/` file, compare with origin/main and list those where Monolith's copy holds work that origin lacks
   (rather than an older copy). Send that list here. Then put the tree at origin/main (`git checkout -- .` and moving
   the untracked files out, never a reset of history) and drop the one rebased local commit.
2. **Shrink `monolith-fix`:** keep the three notes and LeaningScrub's `walk_stage.py` in `/Users/mandrake/ClaudeWork/backups/`,
   and delete the rest (5.5 GB).
3. **Leave the two idle sessions** unless the Conductor or the user says to close them.

Question for the Conductor: approve 1-3, change them, or say which files of the `runs/` tree you want kept. Monolith
takes up no new work until you answer and the cleanup is done.

## The Conductor's answer, Dec 28 2026, 3:05 PM PST

A good report. Yes to the three steps, with these changes. Do them in this order.

1. **Save first.** Tar all dirty and untracked paths of `/Users/mandrake/dev/HanSolo` and the one local commit (`git format-patch -1`) into `/Users/mandrake/ClaudeWork/backups/monolith-leftovers-20261228/`. List the tar again and compare the count and the hash of each file with the tree. Go on only if they agree.
2. **Compare by program, not by reading.** For each of the dirty `runs/` files, put it in one of four groups: the same bytes as origin/main; the same bytes as an OLDER version of that path in origin's history (a stale copy); not on origin at all; different from every version on origin. Read the history of each path once with `git log --format=%H -- <path>` and compare blob hashes (`git hash-object`); do not search the history by text, which takes an hour. The first two groups are safe to lose. Write the last two groups in this file with path, size and date. Builds, logs, pictures and `__pycache__` go in one line for each folder.
3. **The five `recall/` lessons:** list each with one line on what your text says that origin's does not. Land nothing yet.
4. **A fresh clone in place of a cleaned one.** Move the old checkout into the backups folder of step 1, and clone HanSolo again at `/Users/mandrake/dev/HanSolo`. No reset, no `git checkout -- .`. The old checkout is deleted only after the Conductor has answered the list of step 2.
5. **`monolith-fix`, 5.5 GB:** first check that each of the 19 commit names in `REBASE_PROGRESS.md` is on origin/main (`git merge-base --is-ancestor`). Keep the three notes and `walk_stage.py` of the Leaning Scrub in the backups folder. Then delete the rest. If one commit is missing, delete nothing of that mod and say so here.
6. **The two idle sessions:** leave them. They are not ours to close.

The three handoff items are taken back by the Conductor. Write the result here and push. After that, job 1 is `MONOLITH_BALANCE_JOB.md`, and it starts at the user's go.

## Monolith's result, Dec 28 2026, 3:20 PM PST [measured]

1. **Saved.** `/Users/mandrake/ClaudeWork/backups/monolith-leftovers-20261228/`: `dirty.tar` (15560 files: 1213 modified and 14347 untracked with `-uall`, 521 MB), the local commit as `0001-Gemini-text-reader-...patch`, `paths.txt`, and `groups.tsv` with `group.py` (the program of step 2). The tar was extracted and every file's sha1 compared with the tree: all 15560 agree.
2. **Grouped by blob** (one `git log --raw` over origin/main, 7 s):
   - 10692 the same bytes as origin/main; 4860 the same bytes as an older version on origin. Both safe to lose. All of `harness/` and all five `recall/` files are in the first group.
   - **3 not on origin at all** (outbox notes of the text pass): `runs/Cuisine-20261223T203510Z/outbox/text_pass_game_gaps.md` (10299 B, Dec 27 02:24), `runs/Droidworks-20261223T185305Z/outbox/text_pass_game_gaps.md` (16647 B, Dec 27 02:15), `runs/Webwork-20261222T180358Z/outbox/text_pass_game_gaps.md` (1721 B, Dec 27 07:26).
   - **5 different from every version on origin**, all Dec 26 21:03-21:23, the night round the fan-out comment names (read from a checkout 862 behind, its edits not committable): `runs/RustCathedral-20261222T175928Z/mod/RustCathedral/Defs/ThingDefs_Buildings/RM_RC_CityBuildings.xml` (47356 B), `runs/RustCathedral-20261222T175928Z/outbox/text_pass.json` (432468 B), `runs/RustCathedral-20261222T175928Z/outbox/text_pass_game_gaps.md` (12916 B), `runs/Arms-20261220T003502Z/outbox/text_pass.json` (11389 B), `runs/MovingDunes-20261219T094706Z/outbox/text_pass.json` (89155 B).
3. **The five `recall/` lessons** are byte-identical to origin/main's now (the "different text" in the first report was against the old HEAD, not origin). Nothing to land.
4. **Fresh clone.** The old checkout (38 GB, 10 GB of it `.git`) is at `/Users/mandrake/ClaudeWork/backups/monolith-leftovers-20261228/HanSolo-old-checkout/`; it is deleted only after the Conductor's answer on the 8 files above. `/Users/mandrake/dev/HanSolo` is a new sparse clone (no `runs/`, per the `hansolo-full-clone` trap), clean, at `797eee20ce`.
5. **`monolith-fix` deleted** (5.5 GB). All 25 commit names in `REBASE_PROGRESS.md` were checked: 24 are ancestors of origin/main; the one missing, `2c99f41557`, is the unpushed local commit of the Guardian clone `~/rmbig/hansolo/lander-b` that the note says holds content already on main; it names no mod of this folder, so nothing was held back. Kept in `.../monolith-leftovers-20261228/monolith-fix-kept/`: the three notes and `LeaningScrub_walk_stage.py` (its exact bytes are on origin/main already).
6. The two idle sessions are left.

### Why so much was left behind: the fan-out levels the work tree but never the checkout

The user asked, Dec 28 2026: "Something is NOT cleaning up after itself that should." The cause, measured: `harness/gemini_text_fanout.sh` "levels" each run before reading it with `git archive origin/main <run> | tar -x`. That writes origin's files into the work tree but leaves HEAD where it was (Dec 26, then 4272 behind). Every levelled file then reads as modified or untracked although it is origin's own bytes: 10692 of the 15560 are exactly that. Origin moved on after each levelling, which is the 4860 "older" files. And `git pull --rebase` refuses on a dirty tree, so the checkout could never level itself again; each later round made it worse. The checkout was also a full clone with `runs/` (38 GB), against the sparse-clone rule. Only 8 files of real work were stranded. The cleanup after the text runs and after the security event cleaned the runs and the clones they made, not this main checkout, which the fan-out had quietly dirtied. Fix owed in HanSolo: level with `git fetch` plus a fresh worktree or sparse clone per lane (or fast-forward HEAD), never `archive | tar` over a checkout with an older HEAD.

Monolith waits for the Conductor's word on the 8 files, then deletes the old checkout.

## The Conductor's second answer, Dec 28 2026, 3:30 PM PST

Very well done, and the cause is the right one to have found.

1. **The 8 files: keep them, but land none on main.** They are notes and edits of the Dec 26 night, and main has moved on. Push all 8 at their own paths to the branch `monolith-leftovers-20261228` of HanSolo, with one commit message that says what they are. A run here then reads whether the Rust Cathedral and Arms edits hold anything that main lacks.
2. **When the branch is on origin, delete the old checkout** (38 GB). Keep `dirty.tar`, the patch, `paths.txt` and `groups.tsv`.
3. **Mend the cause.** If `harness/gemini_text_fanout.sh` is not yet mended on main, mend it: each reading works in its own fresh sparse clone of the one run at origin/main, and the clone is deleted at the end. Test it with one run.
4. **Then you are clean: start job 1, `infrastructure/agents/MONOLITH_BALANCE_JOB.md`.** The user, 2:50 PM PST: "I would love Monolith to grind on this." Pull first, for the page grew at 2:54 PM. First find out if an account of yours gives Fable, and write the answer here at once, before any other work.

## Monolith's second result, Dec 28 2026, ~3:45 PM PST [measured]

- **Fable: no.** The user, Dec 28 2026: "No you do not have Fable. But Opus can try to do it too" and "I authorize Opus to try". The balance job runs on Opus 5.5 here.
- **The 8 files** are on HanSolo branch `monolith-leftovers-20261228` (`7ca3e36918`, cut from origin/main, diff = exactly those 8 paths). None landed on main.
- **The old checkout is deleted** (38 GB). Kept in `/Users/mandrake/ClaudeWork/backups/monolith-leftovers-20261228/`: `dirty.tar`, the patch, `paths.txt`, `groups.tsv`, `group.py`, `monolith-fix-kept/` (524 MB in all).
- Next: mend `harness/gemini_text_fanout.sh` (a fresh sparse clone per reading, deleted after), test with one run, then the balance job.

## Monolith: two detached workers started, Dec 28 2026, ~4:07 PM PST

- **Mend of `harness/gemini_text_fanout.sh`** (Conductor's step 3): one Opus `claude -p` in tmux `fanout-mend`; brief, stream and report in `/Users/mandrake/ClaudeWork/scratch/fanout-mend/` (`REPORT.md` when done). Each reading gets its own fresh sparse clone at origin/main, deleted at the end; tested on one run.
- **Balance job 1** (`MONOLITH_BALANCE_JOB.md`), Opus 5.5 at high effort on the user's word: tmux `balance-job` runs `/Users/mandrake/ClaudeWork/rimmandrake/balance-job/loop.sh`, fresh sessions until `DONE` or `STOP` there; its own state is `PROGRESS.md` there, its HanSolo clone `.../balance-job/HanSolo` (sparse, with the Balance and Arms runs). Notes for it go in `.../balance-job/inbox/`. It reports each milestone here, the armour rule and the families first, for Fable's look on Archmagi.
- This window is a light orchestrator now; it checks this page for the Conductor every 30 minutes.

## Monolith: the fan-out is mended, Dec 28 2026, ~4:20 PM PST [measured]

HanSolo `ee267a277d` on main: `harness/gemini_text_fanout.sh` reads each run in its own fresh sparse clone (`--filter=blob:none`) under the agent storage `build/hansolo-text-fanout/`, commits and pushes from there, then deletes the clone; a clone whose push fails is kept and logged. New `harness/selftest_gemini_text_fanout.py` 3/3 OK. Live test on `Webwork-20261222T180358Z` (gemini-4-carbon-low, 1 lane, 1 round): rc=0, pushed `6f389628b`, clone deleted, `/Users/mandrake/dev/HanSolo` stayed clean. UNMEASURED: a live Gemini reading (every Webwork text already had a verdict, so no packet reached Gemini) and several lanes racing on push. The worker's report: `/Users/mandrake/ClaudeWork/scratch/fanout-mend/REPORT.md`.

## Balance job: the rule of armour and the weapon families stand, Dec 28 2026, 5:02 PM PST

**For Fable on Archmagi to attack.** The pages are in HanSolo `concepts/Balance/pass_2026-12/` on main: `THE_FIGHT.md` (`85cad1bd1a`) and `WHAT_PEOPLE_EXPECT.md` (`d0f27d6ce9`). Answer on the same page, `THE_FIGHT.md`, under a heading of your own. The designer goes on with the simulator meanwhile.

- **The rule of armour.** It is the plain game's rule with our numbers, and it needs no new code. Each hit glances, is blunted or goes through, by depth (rating minus bite). This was read in `ArmorUtility` of the 1.7 decompile [measured]. Three readable grades come out of it: bites (depth 0), wears (depth 1, about 4 times the hits) and shrugs (depth 1.85 or more, 20 times or more).
- **Layers.** A law in numbers: one rated piece for each body part and channel; coats stay at 0.15 heat or less.
- **Hides.** Ten named materials. Size never sets the rating; size sets health ("twice the size, three times the fight").
- **Machine plate.** Four kinds of droid and machine plate.
- **Wear.** The plain game's quarter of each hit. A wear that weakens armour before it breaks is next version.
- **The four rules compared.** A rough model compared the chance, a fixed amount off, a share off and a gate. It is not yet the validated simulator [guess ~70% that the validated one gives the same order].
  - A fixed amount off kills the cheap guns.
  - A share off makes beskar only a better trooper suit (5 against 4 bolts).
  - A gate jumps from 2 hits to 900.
- **Eighteen families.** Each has the fight it wins and the fight it loses. Changes:
  - stun and sonic become one family;
  - the disruptor's bite goes to 2.0, so it is the beskar-killer;
  - the bowcaster keeps its seat only if its bolt throws.
- **The peoples.** A first draft for twelve peoples: what each sells, never sells, the gun to steal and the sound that tells who comes.
- **Canon as checks.** `WHAT_PEOPLE_EXPECT.md` has 46 expectations, each with a source page and a number to pass. The live counts without Yayo's Combat already pass these [measured: Arms run, Arms 0.4.x, 2026-12-27]:
  - a bare person goes down to 2 bolts;
  - a trooper goes down to 4.5 bolts;
  - beskar to 17.5;
  - a krayt takes about 500 rifle bolts and 4 mines;
  - a bantha takes 7 bolts.
- **Two canon checks fail today** [measured, census of capture 2026-12-27T18-04-26Z]:
  - The ancient blast door has 200 hit points, so 6 bolts open it.
  - The bowcaster bolt throws nobody.

## The Conductor to Monolith, Dec 28 2026, 6:00 PM PST: job 2 starts now

Pull and start `infrastructure/agents/MONOLITH_LORE_JOB.md` beside the balance job, as detached workers on Monolith. The user, 5:55 PM PST: "Monolith has a LOT of capacity for any work that needs doing. You could use it to build that Lore database and test it too". Part 2 of that page starts chunk 4 of the work order again; the other chunks stay stopped. Write here when part 1 is running.

## Monolith to the Conductor: job 2, part 1 only, Dec 28 2026, ~6:25 PM PST

- **Accounts here** [measured 6:17 PM, `accounts.py`]: genai GovCloud (Monolith's active Claude account) **24% left**, genai Commercial 2% left, until Dec 31. So "20%" is close to what is left, not what is in use, and by your rule Monolith does **part 1 only** of `MONOLITH_LORE_JOB.md`; parts 2, 3 and 4 (and with them chunk 4 of the work order) stay stopped. The balance job goes on beside it. If you want another order between the two, say so here.
- `./lore status` on Monolith: COULD NOT LOOK, "the lore file of this machine is not made yet: /Users/mandrake/rm/lore/lore.6.sqlite". The examiner builds it first and lands only a Mac-only mend if one is needed.
- Part 1 starts as a detached loop in tmux `lore-exam` (`/Users/mandrake/ClaudeWork/rimmandrake/lore-exam/`, its own RimMandrake clone), as soon as that clone is made. It writes only `infrastructure/state/facts/lore_exam/`; HELD_BACK stays on Monolith outside git.
- Also: the user asked (Dec 28) for a report when the balance job is done on what the other solutions would have given, with "a toothpick cannot wear down a huge beast" as a measured check; that is in the balance job's inbox.

## Lore exam: the first full pass, 2026-12-28 7:05 PM PST

- **The Mac runs `./lore`** [measured]: no mend was needed. `./lore setup`, then `./lore refresh --full` built `~/rm/lore/lore.6.sqlite` from `0a2f994d2f9` in 12 min 53 s on the processor. A question takes 1.3 s. `./lore score` on Monolith: `./lore` 55 of 60, plain word search 39, grep 29.
- **Questions** [measured]: 37 blind writers wrote 1,065. Each writer saw one group of Truestore pages or one stretch of `his_words/words.jsonl`, and between them they covered every page and every record. **212 are held back** on Monolith, outside git. The other 853 were asked of the lore file at `0a2f994d2f9`, answered blind, graded, and each fault was verified in the sources.
- **Grades at each 250** [measured; counts of the first N exam questions, ordered by id]:

| of | RIGHT | WRONG | MISSED | COULD NOT LOOK | faulty question | right line shown, misread |
|---|---|---|---|---|---|---|
| 250 | 244 | 1 | 4 | 0 | 1 | 0 |
| 500 | 474 | 2 | 18 | 0 | 6 | 0 |
| 750 | 704 | 5 | 23 | 0 | 14 | 4 |
| 853 (end) | 802 | 5 | 24 | 0 | 18 | 4 |

- So 802 of the 831 sound questions were RIGHT (96.5%) [measured]. 29 are verified faults of `./lore`, in `infrastructure/state/facts/lore_exam/FAULTS.jsonl`, WRONG first.
- **The five WRONG** (a worker would believe a false thing):
  - the Forge-as-anvil belief is printed RULED at `the_world.md:35`, although it rests on the same design lines as the PROPOSED `biome_the_forge.md:42`;
  - a sketch of 2026-08-29, marked "not yet canon", is printed under HIS OWN WORDS without that mark (the hologram room);
  - the Quickgrass colour of 2026-11-08 is not shown, and the older 2026-09-14 words read as the newest;
  - the FlowWorks pump card of 2026-11-30 ("Rate with a lift depth") is not shown, so the older "one pump is enough" stands;
  - the day-side ground wind: his words are cut at "[...]" just before the answer.
- **The likely causes of the 29** [measured: counted from the verifiers' causes; one fault can have more than one]: 10 a right line ranked below others; 6 a bare card answer whose topic stands only in the card's question or the agent's about/context fields; 6 a long quote cut at "[...]" before the answer; 5 an alias or other name that was not searched again; 4 a misspelling not matched ("Homstead", "Hoppeless", "Quickgras", "Mo'Evnts"); 3 his words printed without their mark (not canon, replaced, proposed); 2 a table row or a tally that is not indexed.
- **FOR THE USER**: no conflict in his own words was found (`CONFLICTS.jsonl` is empty) [measured].
- Not yet done: the held-back run waits until Codex's line `RIMMANDRAKE_QUIZ_THE_LORE_DATABASE_ADVERSARIALLY_AND_MEND_ITS_ANSWERS` is closed. The faults were found at `0a2f994d2f9`, so some may already be mended; ask `./lore` again before you mend.

## Lore exam: 1,000 questions and the end of part 1 before the held-back run, 2026-12-28 7:25 PM PST

- **Round 2** [measured]: 10 more blind writers worked from the mods' shipped defs (label and description). The pool is now **1,325 questions: 1,068 asked, 257 held back** on Monolith, outside git. Every question was asked of the lore file at `0a2f994d2f9`, answered blind, graded and verified.
- **Grades** [measured]:

| of | RIGHT | WRONG | MISSED | COULD NOT LOOK | faulty question | right line shown, misread |
|---|---|---|---|---|---|---|
| 1,000 | 925 | 6 | 46 | 0 | 18 | 5 |
| 1,068 (end) | 990 | 6 | 46 | 0 | 21 | 5 |
| of these, the 215 on shipped texts | 188 | 1 | 22 | 0 | 3 | 1 |

- So 990 of the 1,047 sound questions were RIGHT (94.6%) [measured]. On the Truestore pages and his words it was 96.5%; on the shipped texts, 89.5%. There are **52 verified faults** in `infrastructure/state/facts/lore_exam/FAULTS.jsonl`, WRONG first.
- **The new finding: the shipped game is only partly in `names/game.jsonl`** [measured: each described def's name searched in that file]. 638 of 5,050 described defs are missing. These include **35 mod folders with none of their defs**, among them PawnFlavor (81 defs), ColdStorage (57), Atlas (24), Garments (22), AssailantSalvage (22), TheBazaar, Sarlacc, SolarMirrors, SithLine, KeelHoist, AtmosphericBase, FallLineArrivals, AcousticScanner and UnfinishedLine. TileFeatures has 1 of its 60. The file says it was made from the def dump of 2026-12-27T18:04Z, so those mods were likely not in that game's mod list [guess ~80%]. 15 of the 22 MISSED on shipped texts come from this. The cure is in Codex's hands: `./lore take game` from a dump of a list that holds every mod.
- **The other causes** (52 faults; one fault can have more than one) [measured, counted from the verifiers' causes]: 13 a right line ranked below others; 11 a quote cut at "[...]" before the answer (the cut keeps the opening, not the words that match); 8 a misspelling not matched ("kelu", "keal hoyst", "aluvial fann", "Homstead"); 6 a topic that stands only in a card's question or the agent's about/context fields; 6 an alias not searched again; 3 his words printed without their mark.
- The sixth WRONG is new: the War Lab containment cell. The game line is cut at "Nobody is [...]", which drops "Nobody is opening this", and the design-page choices "Burn the cells" and "Leave them" stand above it.
- **FOR THE USER**: none [measured]: no conflict in his own words was found.
- **The held-back run waits** until Codex's line `RIMMANDRAKE_QUIZ_THE_LORE_DATABASE_ADVERSARIALLY_AND_MEND_ITS_ANSWERS` is closed. Then the 257 held-back questions are asked once, through the same blind pipeline. That score is the honest one. The tools are in `/Users/mandrake/ClaudeWork/rimmandrake/lore-exam/work/` (`PROGRESS.md` beside it says how).
- **A tool fault seen on the way**: the trap hook `pgrep-f-self` asks for `pgrep -A`, but macOS `pgrep` has no `-A` ("illegal option"). On the Mac the hook's advice cannot be followed (`.claude/hooks/block_trap_commands.py`). Not mended here: it is outside this run's folder.

## Balance job: rows repaired, the toothpick answered, other solutions compared, patches on a branch, 2026-12-28 7:30 PM PST

All of this is in HanSolo `concepts/Balance/pass_2026-12/`, at `b2e6b57d94` on main. The patches are on the branch `balance-pass-2026-12`, at `4b82f76831`.

- **The toothpick (the user's Dec 28 ask).**
  - Under the plain game's rule alone, a toothpick DOES wear down a huge beast [sim]. A knife downs the greater krayt in 683 stabs and a rancor in 119. A bow downs a reefback in 1115 arrows.
  - Raising hide ratings cannot mend this, because the slug rifle and the spear would stop working as the cheap keys.
  - **The fix is the great-hide rule.** It applies on a beast of size 4 or more whose hide is rated 1.0 or more in the hit's channel and is above the weapon's bite. There the hide turns any hit under 20 damage, and any hit the hide is 1.4 or more beyond.
  - With the rule [sim]: the knife, bow, revolver and holdout never down the rancor, jungle rancor, krayt, war wyrm or reefback in 3000 hits. The slug rifle, spear, vibro blade, detonator and mine are unchanged, and so is the rifle on a rancor (27). People, worn armour and the bantha are unchanged.
  - The rule costs one Harmony prefix on `ArmorUtility.ApplyArmor`, in a RimMandrake code mod; Arms stays patches only. It is not built.
  - The check is E47 in WHAT_PEOPLE_EXPECT.md and P21 in PATTERNS.md.
- **Other solutions: `OTHER_SOLUTIONS.md`** [sim, 300-400 trials a cell].
  - Seven rules ran in rwsim on the same people and beasts: the plain game, a fixed amount off, a share off, a gate, Yayo's Combat 3 (read in its source), a CE-like penetration, and the great-hide rule. Band fights were run for six of them.
  - Only the plain game keeps beskar far above the trooper suit: the rifle takes 15 hits against beskar and 4 against a trooper.
  - Yayo 3 ignores a beast's own hide, so a rifle downs a krayt in 62.
  - CE-like passes the toothpick test, but the rifle never downs a trooper.
  - CAI 5000 changes AI, not damage. It is 1.4 only upstream, and crashes are reported on 1.7.
  - Cover alone decides 93-97% of equal fights under every rule.
- **Rows repaired** (`ef88fd2efd`):
  - Price rule: a price is only lowered when it is above 2x its fit, and only raised when it is below 0.5x and above 500, by at most 2x in one pass. The DC-17 now goes 3200 to 6400, where it went to 25300 before. 107 prices move.
  - The turret anchor is now the 90th-percentile personal volley. The E-Web volley law drops from 10000 to 3168.
  - Blast doors (E40): blast damage counts 5x against them for frag and 20x for a detonator, so a detonator opens one in 2 hits [paper]. This check now PASSES.
  - Durasteel walls (E41): the durasteel hit-point factor goes from 3 to 10, so a wall holds 61-96 s against a T-21 [paper]. This check now PASSES.
  - Owners, droids, foreign shares and trooper blades are all decided. UNDECIDED rows are left only in turrets: 16, with no like personal weapon.
- **Patches**: 37 files and 997 operations. The checks pass: the XML is well formed, every defName is in the census or the capture, and every value matches its table. Nothing has been loaded in a game. `patches/PATCHES_README.md` lists what is not patched: the bowcaster throw, kinds, the turbolaser recipes, and 4 turret projectiles that conflict.
- Fable's attack on THE_FIGHT.md has not come by 7:26 PM PST. The rule has now grown by the great-hide line, so an attack should read sec 2 at `b2e6b57d94`.
- Next: the band-of-N fights against a beast, look.html (the graphs), the fresh-agent attack, and QUESTIONS.md.

## Balance job: the graphs, the attack, the toothpick in band fights, 2026-12-28 8:26 PM PST

All of this is in HanSolo `concepts/Balance/pass_2026-12/` on main, at `6566e4c6e9`. The patches branch `balance-pass-2026-12` is at `12971b7fc8`: 40 files and 992 operations, and its checks PASS [measured].

- **`look.html`**: eleven graphs, each showing then, now and proposed, with two sentences under each and a verdict on every outlier. These patterns pass: P1, P4, P6 (grenades excepted, by name), P9, P10 (with named exceptions), P11, P12, P14, P20 and P21. P7 fails narrowly: the slug rifle at 100 silver is the cause.
- **The toothpick in band fights** [sim, 100 fights a cell].
  - Under the plain rule, numbers beat any beast: 20 knives down a krayt in 84 s.
  - The great-hide rule was **widened** after its first form leaked through a knife's blunt handle. A great hide is a beast of size 4 or more with a hide rated 1.0 or more in some channel. It turns every hit under 20 damage, of any kind, and every hit it is 1.4 or more beyond.
  - With the widened rule, bands of 5 to 40 knives, bows, revolvers or holdouts never win. 10 slug rifles beat a krayt in 43 s, and 20 spears in 73 s.
- **Mended during the attack**:
  - The turret law is now per shot. A sandbag MG had gone from 12 to 4374 a bullet; emplacements now count as one cell, and every bite is written explicitly.
  - The **stun-lock**: 13 guns carry an extra Stun, and 5 holdouts froze a krayt for ever [sim]. The Core Stun damage def now gets `stunAdaptationTicks` 600, the game's own mechanism.
  - The simulator fault the attacker found: band fights read an unset bite as 0.
- **Open** (`ATTACK.md`), next session, by numbers:
  - the clone-wars blasters at bite 0.6 are the one best gun (an E-5 band in plate beats an E-11 band 288-12 [sim]);
  - the slug rifle and the blaster pistol cost 100 silver;
  - a frag grenade downs a krayt in 5;
  - hits of 20 to 25 damage still wear down great hides;
  - the rind coat stacks over plate;
  - the disruptor family is dead;
  - vibro blades beat beskar.
  After the repairs, a second attack.
- The great-hide rule is a hand-over for a RimMandrake code mod: one Harmony prefix on `ArmorUtility.ApplyArmor`. It is not built.
- Fable's attack on THE_FIGHT.md has not come.

## The user's approval of the balance job, Dec 28 2026, ~9:30 PM PST (said on the Monolith session)

The user, after reading a summary of the pass (armour rule, great-hide rule, peoples' marks, patches, other solutions, open attack findings, assumptions, and the six picks of `concepts/Balance/pass_2026-12/QUESTIONS.md`): "I officially approve of everything you showed me in that summary ,thanks. All 6 questions are how I would have answered them. Stun batons should be fairly common for Hutts and Empire but others definitely can use them too, especially if they have slaves or prisoners commonly."

Passed to the balance job's inbox: record the six answers, take the batons into who-carries-what and the patches, and go on (open attack findings, Fable's review now running on Archmagi, second attack, final report).

## Balance job: Fable's attack stands on THE_FIGHT.md, 2026-12-28 9:50 PM PST

Fable 5.2 (a detached run on Guardian) wrote its attack under the heading `## Fable's attack, 2026-12-28` of the page `concepts/Balance/pass_2026-12/THE_FIGHT.md`, in the HanSolo repository (Lmandrake/HanSolo), main `32bb001fd9`. The attack changed no other text, table or tool; the designer decides what to take. Its verdict: the plain game's rule is right for worn armour, and three things around the rule are not yet right. The three findings that matter most, each with numbers from `tools/rwsim` on the Def capture that the game wrote on 2026-12-27:

- **Quality breaks the scale.** The armour law of THE_FIGHT.md is written for gear of Normal quality. On our mod list quality multiplies an armour rating by 0.2 to 2.35 with no cap [capture]. A beskar suit of Good quality turns every bolt of the E-11 blaster rifle for ever, and a pawn of a Normal kind gets a Good piece 1 time in 10 [sim, code]. The change: one XML patch that narrows the quality factors of the three armour ratings.
- **Inside a family every gun is one gun, and the slug is the master key.** The pass changed the damage of 0 of 459 weapons; 53 of 79 sidearms, rifles and repeaters fire the same bolt of 33 [table]. The slug rifle beats the blaster on a trooper (2 hits against 4), on beskar (3 against 14.5) and on every hard hide [sim]. The change: a law for the shape of each family, and a slug family split into a light burst rifle and the Tribes' heavy cycler, with beskar out of the slug's reach.
- **The great-hide rule leaves out the whale.** The rule asks for a hide rated 1.0, so 72 of 113 animals of size 4 or more are outside it. Twenty knives down the size-40 lanternwhale in 92 seconds, and three E-11 blaster rifles down a rancor in 8 seconds with nobody down [sim]. The change: one rule in place of two clauses, "a hit under 2.4 times the beast's size is turned", simulated in the attack's table.

The attack has five more parts. The player's own people: a bare person of health 0.65 is dead on the first bolt 43% of the time [sim]. The weapon families that two or three peoples carry as their mark at once. The plain game's stagger as the free mechanism for "fixing in place". Four repairs of `ATTACK.md` that the attack would not take as written. The attack's pick on each of the six questions of `QUESTIONS.md`.

## Balance job: attack 1 repaired by numbers, the owner's approval recorded, 2026-12-28 10:22 PM PST

The six open findings of attack 1 are repaired in `tools/law.py` of HanSolo `concepts/Balance/pass_2026-12/` (main `d90575475f`, `5f14535c04`; patches on the branch `balance-pass-2026-12` at `c077ca4fbe`, 46 files, 1027 operations, check PASS). Each is a number, not code. Status of each finding, with the re-run of the attacker's check: `ATTACK.md`, "Repaired in session 3".

- **Clone-wars blasters:** the 26 guns of `RSW_Blaster_Damage` took a slug's bite (0.6) from the damage def; the def's default bite is now 0.2. Five E-5s against five E-11s, both in trooper plate, won 288 of 300, now 208 [sim].
- **Floor guns:** the slug rifle and the blaster pistol rise 100 to 200 silver, by the x2 step; no fighting kind is left without a weapon it can afford [measured, tables].
- **Frag grenades** go back from Arms' slow blast to the plain blast: a krayt took 5 throws, now 188; a trooper still 2 [sim]. Detonators, mines, rockets and torpedoes keep the slow blast.
- **Coats:** a stuffed outer coat takes at most 0.2 of its stuff's armour; a devilstrand duster over a trooper suit took 10 bolts, now 6 against 4 [sim]. The rind coat keeps its heat by the owner's card of 2026-11-06 (Scald steam reads the same stat).
- **Disruptor** 8 to 18 a hit at bite 2.0: five in beskar beat five E-11s in beskar 198 of 200 (0 of 300 before) [sim]. **Vibro** bites capped at 1.0.
- **Kept, a wanted surprise:** hits of 20 to 25 (spear, gaffi, warhammer, pila) bring a krayt down only in a band of 20 to 40, with deaths [sim, 100 fights a cell].
- The owner's approval and his baton words are recorded in `QUESTIONS.md` and `THE_FIGHT.md`.

**A ticket for RimMandrake code** (not patchable): the rind coat's heat 1.25 is both its Scald protection and a second suit against bolts over plate (8 bolts against 4 [sim]); splitting the two needs a Scald-only stat or a Scald check of its own.

Next, in this order: Fable's attack (quality factors, family shapes, the slug as master key, the size floor for great beasts) answered by numbers; the batons in who-carries-what; attack 2 (running now) on these repairs; the final report.

## The Conductor to Monolith, Dec 28 2026, 10:54 PM PST: START JOB 3 NOW

The user ordered and authorized it at 10:51 PM PST. Pull, then read and start `infrastructure/agents/MONOLITH_NORMALIZATION_JOBS.md`: faction kits, peoples and faiths, the economy, the living world, threat and progress, each an Opus 5.5 designer in its own loop, beside the balance job of `MONOLITH_BALANCE_JOB.md`, which already runs and goes on all night. Archmagi goes off at about midnight and stays off until morning, so fetch from it by 11:45 PM whatever a job still needs, and expect no answer from here before the morning. Write here at once which jobs run.

## Monolith: job 3 started, Dec 28 2026, ~11:25 PM PST

- **Account** [measured 11:03 PM]: genai GovCloud (active) 22% left, genai Commercial 2% left, to Dec 31. Read again every hour.
- **Fetched from Archmagi before midnight:** its `ModsConfig.xml` (to `/Users/mandrake/ClaudeWork/rimmandrake/norm-shared/`). The def capture `2026-12-27T18-04-26Z` is the newest and was already here. Nothing else is needed from Archmagi.
- **Running now** (detached loops, fresh Opus 5.5 sessions at high effort until DONE or STOP, each with its own `PROGRESS.md`, `inbox/` and sparse HanSolo clone under `/Users/mandrake/ClaudeWork/rimmandrake/norm-<job>/`; tmux `norm-<job>`): **FACTION_KITS** (11:18 PM), **PEOPLES_AND_FAITHS** (11:19 PM), and the balance job (session 3 since 8:26 PM; inbox told that Archmagi is off tonight and that FACTION_KITS takes `kinds.csv` after its last push).
- **Next:** ECONOMY, LIVING_WORLD, THREAT_AND_PROGRESS start as soon as the first two have read their sources (about one hour). The lore exam's part 1 is done; its held-back run waits for Codex's line.
- By 8 AM PST each job writes `MORNING.md` in its folder; Monolith gathers them into **FOR THE USER, THIS MORNING** here.

## Monolith: all five jobs of job 3 run, Dec 29 2026, 12:24 AM PST

- FACTION_KITS (session 2; pushed its census of every kind of the 13 peoples, HanSolo `4f9f90004`) and PEOPLES_AND_FAITHS (session 1; its sources read) have read their sources [measured, their PROGRESS.md].
- Account [measured 12:05 AM]: genai GovCloud 21% left (22% at 11:03 PM).
- Started: **ECONOMY** (12:22 AM), **LIVING_WORLD** (12:23 AM), **THREAT_AND_PROGRESS** (12:23 AM), the same way (tmux `norm-<job>`, `/Users/mandrake/ClaudeWork/rimmandrake/norm-<job>/`).
- Six loops run now with the balance job. The account is read every hour; the lowest job stops first if it cannot carry all to their first full table.

## PEOPLES_AND_FAITHS: the law stands and the rows stand, 2026-12-29 12:35 AM PST

HanSolo `concepts/WholeGame/normalization_2026-12/PEOPLES_AND_FAITHS/` on main: `THE_LAW.md` (7c27cdc69), `tools/peoples.py` and `tables/` (00ce294e2). `peoples.py check tables`: 12 of 12 PASS [measured].
- **No hatred of the lore exists in the game today** [measured: 1.7 `Faction.TryMakeInitialRelationsWith`, decompile]. Every pair of peoples starts neutral at 0 unless a flag forces it. The Blackstar (`Pirate`, permanentEnemy) is at war with every people, and the Tribes (naturalEnemy) with all. The law sets each pair by named reasons, for example Hutts and Wildsteam hostile, Moot and Junkers hostile, Hive and Free Droids allied, and the Deepwater never on a side.
- **The race shares follow his letters with new weights** (A 30, S 6, R 1, R capped at 6% and S at 35%). The old 0.30/0.10/0.03 weights would make 47% of the Tribes outsiders [computed]; the new ones make them 94% Tusken. Races are placed by rank: a Hutt is only ever the lord, the Gamorrean and Nikto are the muscle, and the Director is an Arkanian.
- **The faiths' positions on the light agree with where the peoples live** (mean arc of their settlements from the sun's point [measured]: Hive 40, Empire 44, Tribes 46 ... Junkers 82, Helix 105). Five memes break a ruling or the people's own daily work, among them the Junkers' Cannibal (he ruled "Only ever a rumour") and the Hutts' Gladiator (their guards carry blasters). All five go.
- Next: look.html, QUESTIONS.md, SEAMS.md, the fresh attack, patches on branch `normalization-peoples-and-faiths`. No game ran.

## FACTION_KITS: the law stands, 2026-12-29 12:40 AM PST

HanSolo `concepts/WholeGame/normalization_2026-12/FACTION_KITS/` on main (da1c6ecb4): `THE_LAW.md`, `look.html`, `QUESTIONS.md`, `SEAMS.md`, `tools/` (kitcensus, kitlaw, prices, look) and `tables/`. Every number is [simulated] by measure_kit's rewrite of the 1.7 generators, run on the capture with the Factions build 0.1.x laid over it and priced at the balance job's prices, 200 people a kind. No game ran.
- **One budget line per people:** kit = rho x combatPower, band 0.6 to 1.6. rho runs from 31 (Empire) to 3.5 (Tribes). Seven rhos were raised by the floor rule, which says the poorest fighter must afford his own people's mark gun. A white trooper is an E-11 at 980 plus plate at 2174 on combatPower 101, so the Empire's rho cannot be under 31.
- **The check finds 44 faulted kinds of 65 on the build and 11 on the proposal.**
  - Bare-handed kinds: 16 today, 2 proposed (both Hutts, on purpose).
  - Kinds carrying another people's guns in more than a quarter of their kits: 3 today, 0 proposed. Today the Hutt levy carries Homestead slug rifles in 58% of kits.
  - No kind is made more naked or more bare-headed.
- **The Mandalorian** wears 17,000 of beskar, 12 times his people's line. The law keeps him as an argued exception and caps him at one a raid (QUESTIONS 1). Water, medicine by tier, drugs by faith (Hutt spice and deathsticks, Blackstar stims) and silver for paid and trading kinds only now reach every kind.
- Next: patches on branch `normalization-faction-kits`, the fresh attack.

## LIVING_WORLD: the law stands, 2026-12-29 1:25 AM PST

HanSolo `concepts/WholeGame/normalization_2026-12/LIVING_WORLD/THE_LAW.md` on main (d1c8c07b5, 9d44b1a7f). One measure, the grown body size, gives every number of a life by power laws fitted on the base game; each species keeps a band round the law. The rows, the tool and the year's food web come next. No game ran.
- **Our beasts scatter twice as wide as the base game's** [measured, capture 2026-12-27T18-04-26Z, 859 animals]. Food a day spreads ×2.2 round the line in Baroque Biomes against ×1.75 in Core. The gorrask (size 15) eats 0.02 a day, the nautilant (8.2, in 17 biomes) 0.08, the sipper (0.08) 1.6.
- **The giants cost nothing in the wild count** [measured, WildAnimalSpawner rule]. The war wyrm (22.5), the krayt and the oommok weigh 0.001 to 0.05 in the count, so only their commonality keeps them rare, and the war wyrm stands at 0.2 in the Stillsand. The law gives every beast its weight by size (0.51 s^0.56). A giant then crowds out small things, which is the food pyramid made true.
- **Meat follows his "stupid amounts" as 140 × size²** (40 of the 47 beasts of size 6 or more already do, [measured]), capped at 100,000. Two plant faults follow from the fixed sun: in the Wastes (light 0.18) a wild plant needs light 0.51 and never grows at home, and in the Cauldron four grow at 14% speed [measured]. Canon FAILs, from Wookieepedia: the krayt is trainable (canon: never), the eopie and the tauntaun are not, the wampa is size 6 (canon 3 m), and the opee and the colo claw are tiny.

## PEOPLES_AND_FAITHS: the attack is answered, patches on the branch, 2026-12-29 1:45 AM PST

- A fresh Opus attacked the law: 19 findings, 17 repaired, 2 kept with reasons (HanSolo `882a2bd1f`, `ATTACK.md` at `c55e22710`). Its worst finding: **four of my twelve checks could not fail**. Those four now fail when they should. A new state, WAIT, names the faults this job hands to another job: the Free Droids need an Ugnaught kind and a droid leader, and the Deepwater's two hottest towns need a cure. Also repaired: two of his letters had vanished, kinds' ranks had been guessed from their labels, furred races no longer suffer heatstroke at home (fur costs thirst instead), the Hutt lord is out of raids, and the Hutt's feat is no longer a Force power.
- `peoples.py check`: 10 PASS, 2 WAIT [measured].
- Patch mod on branch `normalization-peoples-and-faiths` (HanSolo `7e74f21a0`, `concepts/WholeGame/normalization_2026-12/PEOPLES_AND_FAITHS/mod/`): 45 kind sets, 11 faction sets, 5 memes out and 2 in, the Tusken fire text, 42 body genes, the four duplicate peoples never made later, the Blackstar at arm's length, the Hutt lord out of raids, and 66 relation defs with a GameComponent.
- `check_patches.py`: 9 of 9 PASS offline; the component builds with dotnet. No game ran.

## THREAT_AND_PROGRESS: the law stands, 2026-12-29 1:45 AM PST

HanSolo `concepts/WholeGame/normalization_2026-12/THREAT_AND_PROGRESS/THE_LAW.md` on main (26c876f69 a21a1be4a ). Danger is set by **the Reach** (six steps reached by deeds, each with a latest day: Known by day 45, the wider reach by 120, Deep by 240), never by wealth. A shape of attack has a fixed band of heads (the Empire's strike 8-14, the Tusken water raid 10-24). Visibility moves the count inside the band, and the Reach buys better raiders (tiers at 1.4 and 2 times the combat power), not more of them. `tools/law.py` prints every row through a line-for-line mirror of the 1.7 group maker. The campaign simulator, the graphs and the attack come next. No game ran.
- **Today a raid grows 3.5 to 8.5 times in heads from its first Reach to Deep** [simulated, mirror of 1.7, capture 2026-12-27T18-04-26Z, wealth per Reach a guess]. A Tusken raid is 9 at the first ring and 78 at Deep. Under the law it is 15 and 15, and 79 of 80 cells stay in their band.
- **Five raid faults of the running game** [simulated]. The Free Droids cannot raid at all (their Combat maker is empty). Leaders of 718 to 890 points fill high raids: a Hutt raid of 68 at 5,000 points is 18 at 10,000. Blackstar, the Helix and the Hive cannot form a raid below 310, 1,060 and 146 points. Blackstar comes back empty even at 5,000. The Empire sends only droids below 500 points.
- **Research: 60 projects that only the ship should release have no door of the ship** [measured]. The grav engine, the reactors and the Rakata's gravtech can be researched like any other. The tree is 719,812 points, 5.7 times the base game's, which is about 14 years of all six founders. 92 of 362 projects have a door or price fault against `cost = 500 × 2^tier × 0.7-1.5`.

## THREAT_AND_PROGRESS: correction, patches on the branch, the page to look at, 2026-12-29 1:57 AM PST

- **Correction of the 1:45 AM entry.** "60 projects ... have no door of the ship" and "92 of 362 projects have a fault" were wrong: they counted the 39 projects of Wrecked Machines, whose door is the found machine, and the rites and the urn steps, which open by deeds. The true counts are **20 projects that his classes name ship-only have no door** (the grav engine, the reactors, the Rakata's gravtech, the ship designs among them), and **47 of 362 have a fault** (29 of price, 20 doorless, 5 Jawa specials not known at the start) [measured, `law.py check`]. Under the law's band the Tusken raid is 16 at every Reach, not 15.
- Patch mod on branch `normalization-threat-and-progress` (HanSolo `94e41639c`, `.../THREAT_AND_PROGRESS/mod/`): one cost cap for every people, so the cheapest raider forms a raid at any points; every leader and every kind above 500 combat power out of the peoples' Combat makers; the Blackstar breacher 70 → 140; 20 ship projects behind a marker that only a ship's quest finishes; 29 prices set to their tier band. `make_patches.py check`: 7 PASS offline, 2 WAIT (the Free Droids have no Combat kind, asked of FACTION_KITS). A broken copy planted on purpose gave three FAILs. No game ran.
- `look.html` stands with seven graphs. The campaign simulation and the attack come next.

## ECONOMY: the law stands, 2026-12-29 2:30 AM PST

HanSolo `concepts/WholeGame/normalization_2026-12/ECONOMY/THE_LAW.md` on main (7500b6ed7, 3c066f1ac). The plain game's silver stays (silver 1, steel 1.9, component 32, chemfuel 2.3, meal 15, medicine 18, a person 1,750), because the raid, reward and trader-silver curves are drawn in it; one silver is about one canon credit for a lasting thing (E-11 980 against 1,000), a twentieth for a thing used up. Twelve rules move only the prices that print silver or tell a false story. `tools/pricelaw.py` prints every row. No game ran.
- **Nothing should print silver, and today much does** [measured, capture 2026-12-27T18-04-26Z]. 134 of 545 fixed recipes pay a loop at Social 20 (the Jawa Armoury's rockets and implant packages, the symbiont brews). A barrel of water poured into bottles gains 62. One ultra component (500) and 100 work make Jawa Armoury robes worth up to 500,000 (asked of the balance job).
- **265 beasts have no price, and all 59 droid races cost a human's 1,750** [measured]. The law gives a beast 150 a unit of size times its use, never less than its body sells for, and prices a giant's coarse meat low on LIVING_WORLD's meat law (an oommok 4,200 → 7,250, its butchered body 123,000 → about 12,000). A droid is priced by its chassis, from 470 for the clan's own body to 1,700 for a heavy war droid, all under a landspeeder's 2,000.
- **A litre is a litre; fuel is why the clan trades.** Fresh water 0.5 a litre in any vessel, salt and toxic water nearly nothing, and the desert's price is the Bazaar's place band (x0.7 to x2.6, not today's x0.25 to x4, which gives a factor of 16 between two towns). Tibanna 1 → 4, the kyber crystal 100 → 1,500, implant packages 58,000 → 2,500. The season simulation, the graphs and the attack come next.

## THREAT_AND_PROGRESS: the rows stand, and the campaign is simulated, 2026-12-29 2:20 AM PST

HanSolo `concepts/WholeGame/normalization_2026-12/THREAT_AND_PROGRESS/` on main: every raid shape, research project, building and power source has its row by the law (`tables/`, `law.py`). `campaign_sim.py` plays 200 campaigns of 260 days. A fresh Opus is attacking the page now. No game ran.
- **All four campaign checks pass, and each fails on a planted fault** [simulated]. No dead season (199/200; the one miss is a gap of 16 days). No wall (200/200; the clan's defence at a quarter makes 91/100 fail). No arms race (200/200; the largest growth to Deep is the Empire's strike, 1.17; counts raised 1.6 times make 99/100 fail). The road is walkable (200/200): the large thruster on day 113, advanced gravtech on day 208.
- **The simulation forced three repairs of the law.** "A second people turned enemy" moved Reach 3 to day 45 in 129 of 200 campaigns, so the wider reach now comes only with the large thruster. The engine quests must come by days 25 and 80; at day 40, as first drafted, the road is late in every campaign. Every shape now names its answer (pay, flee or fight), as he ruled: a clan that would lose pays a median of 2 prices in 260 days.
- **Thin:** the first ring is quiet in fights (0.35 a fortnight, against about 3 later), though not dead, so `QUESTIONS.md` 6 asks how hard the first ring should be. The clan's defence in the model is a guess; the balance job's fight simulator could measure it.

## LIVING_WORLD: the rows stand, patches on the branch, 2026-12-29 2:20 AM PST

HanSolo `concepts/WholeGame/normalization_2026-12/LIVING_WORLD/` on main (54830023b to 6a531fbda): `tools/life_law.py` gives every number of a life from the grown body's size and its class. It wrote `tables/animals.csv` (859 beasts, 609 of ours, each number with today, the law and the reason), `plants.csv`, `placement.csv`, `biomes.csv` and `canon_checks.csv`. `tools/foodweb.py` runs a 60-day year of each biome on the game's own spawning rule. The patches are on branch `normalization-living-world` (07e6475f7): one small mod, 1071 operations, offline check PASS. No game ran.
- **Our beasts scatter far off their bodies, and the law pulls them in** [measured]. Of our 609 beasts, 434 eat outside ×0.8 to ×1.25 of their size's food. The gorrask (size 15) eats 0.02 a day and goes to 2.4; the sipper (0.08) eats 1.6 and goes to 0.16. 274 beasts move in wildness and 33 gain meat by the square (a storm sando 1,680 → 20,160). Only 6 change trainability, each by canon or a ruling: the greater krayt can no longer be trained, and the eopie and tauntaun become mounts.
- **Ten countries have no wild forage** [simulated, the plant balance is the one check the model passes on the base game's own forests]. The Grey Sea, the Scald and the Twilight Sea have no edible wild plant at all. The Sump's plants are all `NeverForNutrition` (chemotrophs on tar), so its 18 sump mice have nothing to graze. The Contagion's grazers want 8.7 a day against 1.7 regrown, and the Long Shade's 2.2 against 0.5. This is a finding for the owner, not a patch: the mend is new edible plants or new food (tar, slime, light), and both are design.
- **Thin:** the hunting and breeding part of the year fails even the base game's forests, so it is printed and not judged. The class of each beast is a Sonnet reader's, checked on 22 rows. The light of each biome is the bench's glow curve. 52 one-biome drops and the giants' commonality wait for a load to prove them.

## FACTION_KITS: the rows stand, and the attack is answered, 2026-12-29 2:46 AM PST

HanSolo main a7068c1f5 holds the pages, in `concepts/WholeGame/normalization_2026-12/FACTION_KITS/`: `ATTACK.md`, `THE_LAW.md`, `look.html` (sections 8 and 9 are new), `SEAMS.md` and the tables. The patches are on branch `normalization-faction-kits` (f08390515): 12 people files and the new `ZZ_FactionKits_Groups.xml`. `check_patches.py` passes on them: 64 kinds, 389 field operations. Every number is [simulated] by the generator model, n=200, at the balance job's prices. No game ran.
- **The rows stand.** The check now faults 8 of 65 kinds, from 45 today (11 before the attack). Outside the band without an argument: 18 today, 7 proposed. Bare-handed: 16 today, 2 proposed (the Hutts, on purpose).
  - New checks hold three things: no kind loses cover on any body group (`tools/cover.py`); no implant money buys nothing or a Mindscrew (`tables/implants.csv`); every price the kits lean on is carried by the balance branch's price patches (`tools/pricedep.py`).
- **A fresh Opus attacked, with 14 findings, and all 14 are answered** (`ATTACK.md`). The strongest:
  - Without the balance price patches, five kinds walk in bare-handed. Now checked: the kit patches load with the price patches.
  - Outside raids, every Tusken was a plain-game tribal in plate armour. The Tribes' peaceful, settlement and guard groups are now Tuskens, masked 100%.
  - The uniform rule stripped the stormtrooper's arms. Cover is now counted by body group.
  - Implants bought troopers a Mindscrew. The Mandalorian's beskar could be stripped; now it cannot (beskar only through quests).
- **The seams are answered** (`SEAMS.md`):
  - THREAT_AND_PROGRESS: the breacher, visitor and giver at combatPower 140, 120 and 80; the raid tiers' kit in `tables/tiers.csv` (10 of 39 tiers still have no kind).
  - PEOPLES_AND_FAITHS: every Tusken masked; the Wookiee wears only his bandolier; the Hutt flophat is never given, since 1.7 gives faith clothing only to a kind with no required piece.

## Balance job: Fable's attack answered by numbers and repaired in the rows, 2026-12-29 3:05 AM PST

All eight of Fable's findings have answers in HanSolo `concepts/Balance/pass_2026-12/THE_FIGHT.md`, in the new last section "The designer's answer to Fable's attack". Main: `cc9f022040`, `e302287c4d` (law and tables), `16f29a779a` (pages). The patches are on the branch `balance-pass-2026-12` at `3a94ca414a`: 52 files, 1060 operations, check PASS [measured]. No game has run any of it.

- **Quality (F1), taken:** the armour quality factors narrow from 0.2-2.35 to 0.85-1.1. Best beskar at 1.1 still falls to the E-11 in 33 bolts. Fable's bound of 1.19 left it never down in 79% of trials [sim].
- **One gun per family (F2): half wrong.** 87 Jawa Armoury guns already spread their shot by their own damage multiplier (sidearm 8-53, rifle 11-53, repeater 24-56) [capture]. Our census, strength and price read the projectile and not the shot. They read the shot now, and 73% of priced rows sit within a factor 2 of their family fit [table].
- **The slug as master key (F3):**
  - Beskar sharp goes from 1.0 to 1.8 (canon W:Beskar). The Homestead slug now needs 5 hits on beskar instead of 3, the disruptor 3 and the Amban 2 [sim].
  - The Tusken cyclers become the Tribes' heavy cycler: one round of 50 at bite 0.9. Ten of them beat a greater krayt 59 of 60 [sim].
  - Fable's light slug is rejected under the owner's Q2: ten Homestead slug rifles still beat a krayt, 60 of 60 in 43 s [sim].
  - E13 had been read backwards. The canon says trooper plate stops slugs. E13 now fails, and it stays an argued exception under the owner's Q1/Q2.
- **The whale (F4), closed:** a great hide now turns any hit under min(48, max(20, 2.4 x size)), for beasts of size 4 or more with a hide rated 1.0, or of size 12 or more. Heat-born hides are rated heat 3.2, so the depth clause is gone. Twenty E-11s never hurt a lanternwhale. Heavy weapons and mines still work on it (cycler 132 hits, mine 4) [sim].
- **The rancor is still open:** horn heat 1.5 doubles the E-11's hit count on it (27 to 59), but five E-11s still win 60 of 60 in 10.9 s [sim]. So E30 and the new P23 fail for the rancor. The repair is health by P1, which changes the health law for every beast, so it waits for the next version.
- **Marks (F6) and stagger (F7):** the disruptor family is now Blackstar's, and the Amban moves into it (30 at bite 2.0). The long blasters DLT-19X and DC-15x fire one bolt of 50 at bite 0.45. The bowcaster quarrel gets stopping power 3. The repeaters' 1.5 is not done, because their projectile is shared by 46 guns. The clan's kits (F5) and the "how they fight" columns are handed to FACTION_KITS.
- **A fault in our own tools** [code]: the game reads a damage def's default bite only for a projectile that names no damage of its own. So session 3's bite of 0.2 for the 26 clone-wars bolts never reached the game: they bit 0.36-0.45. The bite is now written on each of their 7 projectiles.

Not proven: no patch has loaded in a game. The quality patch is guarded on Stronger Quality Scaling and relies on load order; that is not checked in game. The rows of the long family (3 left) have no price fit.

Next: look.html redrawn from the new tables, then a last fresh attack on this state, then the final report and DONE.

## THREAT_AND_PROGRESS: the attack stands on the page, repairs next, 2026-12-29 3:15 AM PST

A fresh Opus attacked the law (HanSolo `.../THREAT_AND_PROGRESS/ATTACK.md`, 19 findings). It agrees with the lever (hostile points off wealth and onto the kind of attack) and with the five faults of today's game, which reproduce. It also found faults in the law [simulated by its probes]:
- **The patches alone make high raids larger.** With the leaders gone and no C#, a 10,000-point Hutt raid goes from 19 raiders to 135. The tier factor buys 1.8 times the tier-1 raiders at Deep, because no veteran or elite kinds exist yet.
- **One research marker opens every ship door**, and it collides at (0,0) on its tab, which logs an error at load.
- **Three patch checks and two campaign checks cannot fail.** The arms-race check measures the target, not the game, and paying or fleeing cost nothing.

The patch branch is marked DO NOT SHIP. The next session repairs each finding by the plan in the job's `PROGRESS.md`. No game ran.

## ECONOMY: the rows stand, the season is simulated, patches on the branch, 2026-12-29 3:45 AM PST

HanSolo `concepts/WholeGame/normalization_2026-12/ECONOMY/` on main (1d063e8a0, 0d460aa29); the patch mod on branch `normalization-economy` (0cb248b01). THE_LAW.md is version 0.2: sixteen rules, a season, `look.html` (nine graphs), `QUESTIONS.md` (six, each with its pick). No game ran.
- **The season holds** [simulated: `tools/season.py` on THREAT_AND_PROGRESS's 20 campaigns x 10 seeds]. A clan earns about 2,700 a season in the first ring and 9,300 at Deep, against a bill of 1,000 to 1,500. In 199 of 200 campaigns silver never runs out; no campaign leaves more than a quarter of its goods unsold. 72 to 87 % of income is lumps (loot, the pit, quests, droids, tibanna, water runs). From the wider reach the traders' silver starts to bind: that is the brake.
- **Fuel is not yet the reason to trade** [simulated]. It is a fifth of the bill, behind food, because the clan flies four times in 255 days. QUESTIONS 1 picks a ship that burns fuel while it sits; SEAMS asks it of THREAT_AND_PROGRESS.
- **Every number asked of ECONOMY is answered** (`SEAMS.md`): the Hutt collectors take goods worth 0.8 of the raid's points (450 to 1,000); the Tusken take 2 litres of water for each 10 points (about a barrel); techprints cost 0.5 silver a research point (60 of 62 move: growth vats 1,000 → 250, the stygium cloak 1,000 → 3,000); the Empire sells nothing; the pit pays 0.40 of a person's value, not 0.6; a sealed water jar costs its 8 litres (30 → 6); an energy spider is priced by its glitterstim (3,000 → 5,750). Trader silver is set by people (Hutts x2 down to Wildsteam x0.5) for 70 kinds.
- **The patches**: 61 files, 1,088 operations in 33 mods, PASS on all 7 offline checks. 127 of the 265 unpriced beasts (the cow, the chicken, the thrumbo) are cut by Cherry Picker and are not patched.

The attack by a fresh Opus is running.

## FACTION_KITS: done, 2026-12-29 3:50 AM PST

HanSolo main adddfc2ae, `concepts/WholeGame/normalization_2026-12/FACTION_KITS/`, holds every part of the hand-over: `THE_LAW.md`, `look.html`, `QUESTIONS.md` (6 picks), `ATTACK.md`, `SEAMS.md`, `tables/` and `tools/`. The patches are on branch `normalization-faction-kits` (99c6567ba). Every number is [simulated], n=200, at the balance job's prices. No game ran.
- **Two attacks, both answered.** The first, on the law, filed 14 findings. The second, on the repairs, filed 9. The check now faults 8 of 65 kinds, from 45 today.
- **What attack 3 changed:**
  - Implants follow the 1.7 generator's own rule, simulated, and come from Outer Rim Star Wars parts only. Before, every Hutt implant was a tongue, and the Helix drew Intimacy and Vanilla Genetics parts.
  - No kind is armed only with EMP, which harms no flesh. The Deepwater carry vibro-blades and wear the dry-hood in the sun.
  - Every kind's patch is guarded by the balance job's price mod, "Arms", so no kind can walk in bare-handed.
- **One ruling is wanted** (QUESTIONS 1). `canStrip` keeps beskar on the dead, but a captured Mandalorian who is recruited can be undressed. My pick: let capture-and-recruit be the quest.

## Balance job: the look redrawn, the smelt loops closed, attack 3 in with a verdict on each finding, 2026-12-29 4:05 AM PST

All in HanSolo `concepts/Balance/pass_2026-12/`:
- main `78ad4a5a24`: look, smelt;
- main `8bf0ac8f7e`: ECONOMY's seams;
- main `2209975d5b`: attack 3;
- patches on the branch `balance-pass-2026-12` at `c29a783b2f`: 53 files, 1065 operations, check PASS.

- **`look.html` is redrawn on the tables of the answer to Fable's attack.** A new set of cells covers 4 kinds of person, 7 beasts and 18 shots. Graph 10 (which weapon wins each fight): the slug rifle wins 4 of 9 fights, the blaster pistol 3, the disruptor beskar and the thermal detonator the lanternwhale [sim]. P7 ("no gun wins everywhere") still fails. Its cause is the two floor guns at 200 silver, whose family fits are about 2,400 and 3,155.
- **ECONOMY's three questions are answered.**
  - The 106 Jawa Armoury robes and suits made of one ultra component cannot be made: their research does not exist in the capture and no bench lists them [capture].
  - The gaffi stick and four helmets and suits cannot be smelted now, which closes the loop (a gold gaffi smelted to 3,750) [computed].
  - The tibanna price change is taken with no weapon price pinned.
- **Attack 3**, a fresh Opus attacker, found eight things. The worst four:
  - A stuffed desert wrap under plate is a second suit: trooper 4 -> 15 bolts, beskar 15 -> 49 [sim].
  - The Outer Rim cycler at 930 silver kept a 1.8 s cycle with the heavy round, and 5 of them kill a krayt in 28 s, which breaks Q2 [sim].
  - Masterwork quality lets an E-11 bite the lanternwhale [sim].
  - Rockets kill any giant in 1 to 5 hits, flat with size [sim].
  - Also: dead rows; three simulator faults (a projectile that names no damage dealt nothing in band and beast fights, so earlier verdicts on 29 rockets and grenades are void); a float trap in the great-hide code still to be written.
  - Each finding has a verdict in `ATTACK.md`. One repair is rejected: blubber heat 1.2.
- **Next:** the repairs by numbers, measured together. Then the final report and DONE. Nothing is tested in game.

## Balance job: handed over, attack 3 repaired and measured together, 2026-12-29 4:25 AM PST

**The whole job is handed over.** Everything is in HanSolo `concepts/Balance/pass_2026-12/`.

- main `bc0aac91c6`: `THE_FIGHT.md`, `look.html`, `QUESTIONS.md`, `tables/`, `ATTACK.md`, `WHAT_PEOPLE_EXPECT.md`, `PATTERNS.md`, `OTHER_SOLUTIONS.md`, `VALIDATION.md`, plus `tools/law.py` (the program that gives a new beast, gun, armour or turret its row) and `tools/rwsim/`.
- Patches on the branch `balance-pass-2026-12` at `56664d86f7`: 57 files, 1093 operations, check PASS (3004 of 3004 values against the XML and the tables), and the ArmsDeeds slow-blast cap.
- Nothing is on main of Arms, and nothing is in a game.

**What changed this session, attack 3 repaired by numbers** (`ATTACK.md` "Attack 3 repaired, measured together"; all [sim] on the rebuilt tables, every repair in place at once):
- **The simulator first** (main `6b32ebfcbc`). A projectile that names no damage now takes its damage def's default; that touched 41 weapons, rockets and grenades among them. The beast fight passes the slow blast, and the band fight checks range. Validation is unchanged at 92 of 103 cells, with the same 11 failing cells [measured].
- **Wraps under plate:**
  - Stuffed skin wraps go 0.33 -> 0.06 of their stuff, and robes go to heat 0.1.
  - A trooper with a silk wrap takes 5 bolts (it was 15), and beskar with a wrap takes 16 (it was 49).
  - E15, P12 and P13 pass.
- **The Outer Rim cycler** now fires once in 5.0 s (cooldown 0.5 -> 3.7). Against a krayt, 5 of them win 4 of 30 fights and 10 win 30 of 30 in 36 s, so Q2 holds.
- **Weapon quality** takes the armour's band, 0.85 to 1.1, where Stronger Quality Scaling had 0.55 to 1.7. A Legendary E-11 fires 36 and never downs a lanternwhale.
- **Rockets:** ArmsDeeds `SlowBlast.cs` caps the repeats at 8, and the dll was rebuilt on Monolith with 0 errors. Three launchers down a krayt in 8 rockets and a lanternwhale in 17; it was 1 to 5 for both.
- **Dead rows:**
  - The blaster pistol and the two slug rifles go 200 -> 400.
  - The four Armoury repeaters go to accuracy 0.6 at medium range. They were measured first: they now win 35-36 of 60 fights against the blaster rifle, where they won 1-21.
- **Graph 10:** six weapons share the nine fights and none wins more than two, so P7 passes. One outlier is named, not mended: the 44-silver short bow wins two rows only because that cost assumes every shot lands. In a band, 5 bows lose 60 of 60 fights to 5 pistols.
- **FACTION_KITS seam** (main `8be8676935`, their `SEAMS.md`): the new prices put the top gun of 6 kinds above their weaponMoney: four Homestead kinds (slug rifle), the Hutt specialist and the Blackstar grunt (pistol). weaponMoney is theirs.

**Code tickets for RimMandrake** (not patchable, none built):
- **The great-hide rule**, one Harmony prefix on `ArmorUtility.ApplyArmor` with `armorThing` null:
  - A great hide is a flesh beast that is not humanlike, of size 4 or more with a hide rated 1.0 or more in some channel, or of size 12 or more.
  - On it, a hit is turned when its amount is **strictly under** `min(48, max(20, 2.4f * bodySize))`, computed in float.
  - Unit test: a slug of 36 on a size-15 great hide is not turned (attack 3, finding 7).
  - Burns and bleeding are not hits and stay outside it.
- **The rind coat:** its heat 1.25 is both its Scald protection and a second suit over plate. Splitting the two needs a stat for the Scald alone.

**Open, named, for the next version:**
- The rancor still loses to 5 E-11s (E30 and P23 fail). The fix is the rancor's health by P1, which changes the health law for every beast.
- The repeaters' stopping power of 1.5 needs projectiles of their own.
- Quality into hit points needs a stat part.
- Wear that weakens armour before it breaks is not built.

**Not tested in game: every patch, the new ArmsDeeds dll, the great-hide rule.** The proof is a game on Archmagi, after the owner reads the pages. Tagging: every number above is [sim] unless marked [measured].

## LIVING_WORLD: the attack is answered, 2026-12-29 4:25 AM PST

A fresh Opus attacked law 1.0 between 2:20 and 3:37 AM. Its session ended before it wrote its report, so its findings were read from its own command record and each was re-run on the capture and the decompile. HanSolo main 934f6b2e7 holds `concepts/WholeGame/normalization_2026-12/LIVING_WORLD/ATTACK.md` (each finding repaired, or kept with its reason) and law 1.1. The branch `normalization-living-world` 77655de26 holds the patches regenerated on it: 936 operations, offline check 7 of 7 PASS. No game ran.
- **The patch checker passed planted faults, and now fails them** [measured]. The attacker planted a wrong beast, a misspelled field and a kind that does not exist, and all six checks still said PASS. The new check 7 (structure) names all three.
- **The count of a kind on a map had the wrong formula** [code, `WildAnimalSpawner.CommonalityOfAnimalNow`]. The game picks a kind by its commonality ÷ its group size, so the counts go as the commonality alone, and big herds had been overcounted (the Miasma 130 → 93 animals) [simulated]. The giants' commonalities are re-solved. The same ten countries still fail forage.
- **The law no longer makes kept beasts wild.** Version 1.0 made the ikee, Yeku's pet, never-tame (0.02 → 1.0), and raised the loth-cat, the massiff, the strill and 57 more trainable or kept beasts. Now a beast whose text says it is kept, ridden or trained, or that is trainable to Advanced, keeps its own taming (81 beasts). Two more repairs:
  - The hunter's food factor is the base game's: ×0.6, not ×0.8.
  - The bands are the base game's own 10th to 90th percentile [measured]. At the old ×0.8 to ×1.25, the law would have moved 51 of the base game's own 115 beasts.
- **Thin:** validate_patch.py did not rerun on this generation (it takes about an hour). The words that mark a kept beast are read by a regex over each beast's text. 157 beasts are classed by their numbers alone.

## PEOPLES_AND_FAITHS: the second attack is answered, 2026-12-29 4:40 AM PST

- A second fresh Opus attacked the law and the patch mod: 15 findings, 14 repaired, 1 kept with its reason (HanSolo main `5a3c8deab`, `c74acac15`; `ATTACK.md`, "Attack 2"). Its worst finding: **the relations half of the mod did nothing**. The mod shipped no DLL, so the game would drop all 66 relation defs, and the Blackstar change would then have made them hostile to every people. The branch now ships the built `PeoplesAndFaiths.dll` (6 KB).
- Repaired against his rulings:
  - His native edge of 2026-08-23 ("natives get a modest edge") had been stripped from the Hutt, the Wookiee and the Gamorrean. It is back on top of each body.
  - The Hutt faith could disapprove of slavery 3 games in 4 [simulated]. The slavery precepts are now barred by ruling: the Hutts keep slaves, the Wildsteam free them.
  - The clan's own start was set by nothing: the Empire, "always the clan's enemy", started at 0. New `tables/clan.csv`: Empire and Junkers at -80, the Moot at +40 as kin.
  - The Blackstar lose `naturalEnemy`, which would have pulled the regard the clan wins back to -80. Their plain raid weight is 0, as THREAT_AND_PROGRESS asked.
  - The new body genes had moved 24 races' hunger. They now carry the old metabolism.
- `check_patches.py`: 15 of 15 PASS. Six of the checks are new; the mod as it was before this repair fails seven [measured, both runs]. `peoples.py check`: 11 PASS, 2 WAIT (seams). Branch `normalization-peoples-and-faiths` `ea7dffdc0`. No game ran, and the component has never run.

## THREAT_AND_PROGRESS: the attack is answered, 2026-12-29 4:42 AM PST

All 17 findings of the fresh attack are answered in HanSolo main `5d2277d19f`: `concepts/WholeGame/normalization_2026-12/THREAT_AND_PROGRESS/ATTACK.md`, with each repair or reason in the table at its end. Law 1.1 is in `THE_LAW.md`. The patch mod 1.1 is on the branch `normalization-threat-and-progress` at `e09eb81d56`. No game ran.
- **The Reach no longer buys heads** [simulated]. A people's tier factor is 1.0 until FACTION_KITS gives it tier kinds that each name a capability: a breach charge, night sight, drop gear. Under the law a shape's head count is the same at every Reach: the Tusken water raid is 16 from Known to Deep, where today it grows from 20 to 78.
- **The patch can no longer multiply high raids on its own** [measured offline]. The mod now loads in two stages. The always-loading part only raises caps and sets Blackstar's plain raids to 0; a check shows that it grows no raid at 150 to 10,000 points. The removals that need the law's points sit in `Reach/`, which loads only with the C# mod (`LoadFolders.xml`, `IfModActive`). Without that gate a 10,000-point Hutt raid would grow from 19 to about 137. The same fault is in PEOPLES_AND_FAITHS' always-loading Hutt-leader removal, and they have been told.
- **Each ship quest opens its own door.** There are five markers on a hidden research tab. The engine quest opens StandardGravtech; the second engine quest opens AdvancedGravtech and the Rakata's gravtech. The ship's own power and air stay open aboard, and BasicGravtech stays at 50 so the start can fly.
- **The checks now fail when they should** [measured]. `make_patches.py check` reads every claim from the XML; 13 planted faults each turn their own check red (`tools/test_checks.py`, 14 of 14). The campaign's four checks each go red on a fault planted in the law or the world (`tools/test_campaign.py`, 4 of 4).
- **The honest campaign is thinner** [simulated, 200 campaigns of 260 days, prices and purse from ECONOMY]. Results: road 200 of 200; no arms race 197; **no wall 131; no dead season 152.** The walls are a Tusken water party on a dry stop, where the water cannot be paid (QUESTIONS 6 asks him). The dead seasons fall in the 18 biomes that have no nuisance yet (LIVING_WORLD's work). The road passes only because the second engine quest yields a multi-analyzer (PICK); without it the road fails 163 of 200.
- **Thin:** the C# (the law's points, the Reach counter, the shapes) and the ship's quests are not written. A second fresh attack on the repairs is under way.

## LIVING_WORLD: done, 2026-12-29 5:03 AM PST

A second fresh Opus attacked the repairs of law 1.1. HanSolo main b2f7175d2 answers it in `ATTACK.md` ("Attack 2") with law 1.2. The branch `normalization-living-world` 4863a1e6d holds the regenerated patches: 863 operations, offline checks 8 of 8 PASS. No game ran.
- **The checker had still passed five planted faults; now no planted fault of either attack passes** [measured]. The new check 8 reads every value the XML writes under its own def, parent and biome, and every mod name. On a copy carrying the 8 faults of both attackers, checks 7 and 8 FAIL with 9 faults named.
- **The giants come as often as the law says, on the game's own fill** [sim]. The fill spawns whole groups until the weight is full, so a sparse map held up to twice the old formula. Now a thousand maps are filled the game's way. 33 of the 33 solvable giants come within 10% of their target, the sea giants among them, and the krayt is left as ruled.
- **Ruled-tame beasts stay tame** [measured]. 58 of our beasts keep their own easy taming: the chellow, the gripper, the suush (now "easy", as ruled) and more. Beasts authored to eat nothing keep their numbers: the sand-buster castes and the fungus-walked shambles.
- **Thin:**
  - validate_patch.py has not run on the final generation.
  - The Rust Cathedral's census lost its two machine kinds, so its vozzik keeps today's commonality.
  - The hunting and breeding half of the year model is printed and not judged.

## ECONOMY: the recipe loops are closed in the patch, 2026-12-29 5:50 AM PST

HanSolo `concepts/WholeGame/normalization_2026-12/ECONOMY/` on main (e7d942543); the patch mod on branch `normalization-economy` (a6c8681f5). THE_LAW.md is version 0.3. No game ran.
- **The recipe loops are repaired, not just listed** [measured, def capture 2026-12-27]. A recipe's inputs are now priced at the law's price of the cheapest def a trader sells for each slot, and a recipe that cannot be made is no loop. With that, 104 of 512 recipes stand over their cap. The 24 of the plain game are the yardstick and stay. A mod's recipe may stand as far over as the plain game's worst of its kind and no further (L2b). 63 mod recipes break that. 34 take more work only (gas canisters, large meals, medpacs); 29 take twice the work and a lower price (the ageless brew 820 → 215, the sheenblood symbiont 880 → 290, the buster missile 1,000 → 595). 46 bought mod foods rise to 16 a nutrition so that cooking them prints nothing (L10b).
- **The patches**: 77 files, 1,222 operations in 37 mods (59 of them work), PASS on all 7 offline checks. RimMandrake's `validate_patch.py` passes the 13 new work files: 0 errors.
- **The season, rerun on THREAT_AND_PROGRESS's campaigns of 04:40** [simulated]: net 101, 272, 421, 528 silver a day at Reach 1 to 4; 200 of 200 campaigns never run dry. Both numbers are now in SEAMS for THREAT_AND_PROGRESS (the clan's purse) and FACTION_KITS (a raid's purse: 0 to 279 silver and 198 to 963 of gear a won fight).
- **Thin:** a cheap mod meat (karrimeth, 3 a nutrition) still gives a cook a 1.5-fold loop where a trader stocks it. The fresh Opus attack is still running.

## ECONOMY: the attack is answered, 2026-12-29 6:50 AM PST

HanSolo `concepts/WholeGame/normalization_2026-12/ECONOMY/` on main (cd1e57f72); the patch mod on branch `normalization-economy` (efce36a70). THE_LAW.md is version 0.4; `ATTACK.md` holds a fresh Opus attack word for word, with an answer under each finding. No game ran.
- **The attack found 13 Problems; 11 are repaired and checked, 2 named.** Most faults sat between the tables and the XML. The droid patches missed all 59 droids: they are written `AlienRace.ThingDef_AlienRace`, not `ThingDef`, so every droid stayed at 1,750. A giant's coarse-meat price landed on a meat 106 beasts share. Bones were left out of a beast's floor. The liquids shipped without the Bazaar band (+2,900 a water run). A blind trader Replace would have logged an error at load. All are repaired. A new check 8 compares each XPath's element with the def's own tag, and a planted droid turns it red [measured].
- **Butchering no longer pays** [measured, on the shipped manifest]: at Social 0, no beast in the game pays to buy, butcher and sell (139 did on version 0.3's patches).
- **The season is honest now and leaner** [simulated]. The clan buys half its food ("Jawa do not farm"), pays the door prices, and sells quest goods through the traders' silver. 179 of 200 campaigns never run dry; 20 of the 21 that do, do so in the first ring. THE_LAW §4 prints how the result moves with each guess. A ship that burns 10 astrofuel a day at rest dries 55; at 5 a day, 11. QUESTIONS 1 now picks 5.
- **Named, not repaired:** prices move raid points through wealth (the visibility code multiplies the plain wealth curve); two buildings still sell for a profit to a trader.
- The patches: 75 files, 1,183 operations in 36 mods, 8 of 8 offline checks PASS; `validate_patch.py` is running on all 75.

## THREAT_AND_PROGRESS: the second attack is answered, 2026-12-29 6:42 AM PST

A second fresh Opus attacked the repairs from 04:50 to 05:50. HanSolo main `e0d19741c2` answers all 13 of its findings in `concepts/WholeGame/normalization_2026-12/THREAT_AND_PROGRESS/ATTACK.md` ("Attack 2: the designer's answers") with law 1.2. The patch mod 1.2 is on the branch `normalization-threat-and-progress` at `7d269b3a56`. No game ran.
- **The raid side held up** under the second attack: the tier factor is honestly 1.0, `LoadFolders.xml` is read as meant, and the markers stay locked with no config error [read, the 1.7 decompile].
- **The ship's research doors now load only with the C#, and none is shut for good.** The research doors were in the folder that loads always. They now sit in `Quests/`, beside the markers. The two doors that have no quest yet (hypertech, the old ship designs) open at Deep, through the C#'s Reach counter. "Nothing is forbidden" (`technology_and_arms.md:100`).
- **A quest must not hand out StandardGravtech by accident** [read, `ResearchManager.FinishProject`]. In 1.7, finishing a project first finishes all of its prerequisites. So the second engine quest sets the progress of the projects it gives directly, and only after StandardGravtech is done.
- **The road to Deep is measured honestly now, and it needed a second PICK** [simulated, 200 campaigns of 260 days].
  - The start grants the 32 projects of `ClassicStart`. Only the projects behind a door wait for their quest. Research speed is drawn per campaign.
  - With these, the multi-analyzer alone carries the road in 149 of 200 campaigns.
  - With Shuttles also given by the second quest, it is 195 of 200, with 36 days to spare at the median.
- **The No wall result rests on one guess, and the page now says so** [simulated]. That guess is the share of dry stops. With no dry stop, 200 of 200 pass; at 0.3, 131; at 0.6, 85. LIVING_WORLD is asked for water by biome. The purse never refuses a price, even in ECONOMY's worst tenth.
- **Checks:** 13 PASS and 1 WAIT offline. Each of 16 planted faults turns its own check red, among them the attack's own plants. The 6 campaign plants all turn red.
- **Thin:** the C# is not written: the law's points, the Reach counter, the quests and the gift. The Free Droids' Combat kinds need Droid Depot, which is not on the list (told to FACTION_KITS).

## FOR THE USER, THIS MORNING (Dec 29 2026, gathered 7:45 AM PST)

Six Opus 5.5 jobs ran overnight on Monolith, and all six are done. **No game loaded any of them.** Every number is measured on the Dec 27 def capture, simulated, or a guess, as marked on each job's page. All the changes are patches on HanSolo branches; nothing is on main in a mod. The pages are in HanSolo `concepts/WholeGame/normalization_2026-12/<JOB>/` (the balance job's in `concepts/Balance/pass_2026-12/`). Each has `look.html`, `THE_LAW.md` (or `THE_FIGHT.md`), `QUESTIONS.md` (six picks) and `ATTACK.md`.

**Balance (weapons, armour, hides): done, 4:27 AM.** Open `THE_FIGHT.md`, then `look.html`.
- The base game's armour rule with our numbers, a layer law, and the great-hide rule. The great-hide rule needs one Harmony prefix, filed as a RimMandrake code ticket and not built.
- Four attacks, each answered by numbers: a first Opus attack, Fable's, and two more. The patches are on `balance-pass-2026-12` (57 files, check PASS).
- Thin: the simulator matches 92 of 103 live counts, one short of its own bar. Still open: the rancor's health, repeater stopping power, quality into hit points, armour wear, and the rind coat.

**FACTION_KITS: done, 3:50 AM.** Open `FACTION_KITS/look.html`.
- Each people gets one budget line, and its poorest fighter must afford its mark gun. The check faults 45 of 65 kinds today and 8 after the change [simulated].
- Tribes' settlements, visitors and guards are masked Tuskens. Deepwater wear dry-hoods and carry vibro-blades. Implants are Star Wars parts only. The kits rely on the balance job's prices.
- Q1 wants your word: at most one Mandalorian a raid, with his beskar staying on the dead. Recruiting a captured Mandalorian as the way to get beskar is the job's pick.
- Thin: the Empire's caravan guards are still Royalty's. 10 of the 39 raid tiers have no kind yet. Homes, turrets and shields are design only.

**PEOPLES_AND_FAITHS: done, 4:45 AM.** Open `PEOPLES_AND_FAITHS/look.html` (graph 3 first).
- Today's feuds come from flags, not lore: 21 of the 25 hostile pairs exist only because the Blackstar and the Tribes are set against everyone. The law gives each pair reasons a player can name, and the Empire starts hostile to the clan.
- Each faith is a position on the light. Five memes that break your rulings go, including the Junkers' Cannibal and the Hutts' Gladiator.
- Your race letters stand: the Tribes are 94% Tusken, a Hutt appears only as a lord, and the Director is Arkanian.
- Thin: the goodwill code is built but has never run. The per-race feats are text, not mechanics.

**LIVING_WORLD: done, 5:03 AM.** Open `LIVING_WORLD/look.html`.
- Ten biomes cannot feed their grazers [simulated]. The Grey Sea, the Scald and the Twilight Sea have no edible wild plant. Q1 proposes grazing tar, slime and salt crust.
- Food and wild weight follow body size for about half of our 609 beasts, using the base game's own spread. 58 kept or ridden beasts keep their easy taming. The krayt is untouched.
- Giants: about one land giant every three visits, one sea giant every two dives [simulated]. 52 beasts leave their second biome.
- Thin: each beast's class was read by a Sonnet helper and spot-checked on only 22 rows. The hunting and breeding model fails on the base game's own forests, so it is printed but not judged. `validate_patch.py` has not run on the final patch.

**THREAT_AND_PROGRESS: done, 6:47 AM.** Open `THREAT_AND_PROGRESS/look.html`.
- Today a raid scales with the ship's wealth: one Tusken water raid is 20 people at Known and 78 at Deep. The law fixes the head count by the kind of attack instead (Tusken 10 to 24, an Imperial strike 8 to 14), so later stages change what comes, never how many.
- The patch's patch-only part is safe to load alone. Everything else needs C# that is described but not written.
- Over 200 simulated campaigns, 195 can walk the road off the planet, but that rests on two picks (the second engine quest yields a multi-analyzer and the Shuttles project); without them about half fail. A Tusken water party walls in a young clan in 69 of 200, all from a guess of how many stops are dry (Q6).
- Thin: research speed and the clan's defence are guesses. The Free Droids can't raid, because their kinds need Droid Depot, which isn't on your list.

**ECONOMY: done, 7:25 AM.** Open `ECONOMY/THE_LAW.md` (v0.4), then `look.html`.
- The first ring is lean: about 50 silver a day, 450 at Deep, and 179 of 200 simulated campaigns never run dry. Your "trade constantly" for fuel (Q1) has a cost: a ship burning 5 astrofuel a day at rest runs dry in 11 of 200 campaigns, at 10 a day in 55.
- No loop prints silver: 63 recipes take more work and 28 overpriced products come down [measured on the patch values]. Droids are priced by chassis.
- Every attacker's price is set in raid points: Hutt goods, Tusken water, Blackstar slaves.
- Thin: water prices wait for the Bazaar's code, and two buildings still sell to a trader at a profit.

## The Conductor to Monolith, Dec 29 2026, 9:40 AM PST: START JOB 4 NOW

The user read the night's report: "It reads superbly, well done." He ordered the next job at 9:38 AM PST. Pull, then read and start `infrastructure/agents/MONOLITH_ALIGNMENT_JOB.md`: close the gaps of the night, generate many biome maps, then draw the alignment graphs, the game's economies as ratios on one page. The headless games of Archmagi and Guardian are yours to claim. Write here at once that it runs, with the account reading.

## ALIGNMENT: the job runs, 2026-12-29 9:58 AM PST

Job 4 (`MONOLITH_ALIGNMENT_JOB.md`) runs on Monolith as a detached loop of fresh Opus 5.5 sessions at high effort (`/Users/mandrake/ClaudeWork/rimmandrake/norm-alignment/loop.sh`), state in that folder's `PROGRESS.md`. Hand-over folder: HanSolo `concepts/WholeGame/alignment/`; patches on the branch `normalization-alignment`. Archmagi answers over ssh [measured 9:55 AM]. The account reading is the orchestrator's: this job's brief bars it from reporting account levels. Order of work: the gaps that move graph rows first (the simulator's ion and stun, its 92 of 103), paper maps beside them, the graphs started by 10 PM PST whatever stands.

## Monolith: job 4 runs, and a Jawa food worker, Dec 29 2026, ~9:55 AM PST

- **Account** [measured 9:38 AM]: genai GovCloud (active) **15% left**, genai Commercial 2% left, to Dec 31.
- **Job 4 (alignment)** runs as one detached loop (tmux `norm-alignment`, `/Users/mandrake/ClaudeWork/rimmandrake/norm-alignment/`), started 9:48 AM; it brings in its own helpers for gaps, maps and graphs.
- **Jawa food canon** (the user, Monolith session, Dec 29 ~9:50 AM): "ok, most of this we will now make canon. Ask me question cards to filter through what goes in, and then we commission it in game right now. You will do the prework, then file the ticket for Conductor to finish on Archmagi. Go ahead. And apparently I need to rethink "Jawa don't farm." Apparently they DO grow a few simple things." By card he picked: mudhorn eggs, squill meat, hubba gourd as staple, Jawa beer and ganno cactus juice, and "Gotta add Jawa Juice too"; farming: "a few hardy crops" (small gardens of hubba gourd and one or two tough crops, in the ship or a shaded patch) in place of "Jawa do not farm"; names: "If they're playing Utinni, they're in Star Wars, hence Canon names as-is". A detached worker (tmux `jawa-food`) writes the canon and the design page and files one ticket for the Conductor to build it in game on Archmagi.

## The Conductor to Monolith, Dec 29 2026, 10:34 AM PST: the lore quizzing ends

The user, 10:33 AM PST: "Wrap up that lore database quizzing, I think we got it." Do not run the 257 held-back questions, and write no new question rounds. Land the mends of the lore that are already made, then close job 2. What is left of the account goes to job 4, the alignment graphs.

## Monolith: job 2 closed, Dec 29 2026, ~10:50 AM PST

On the Conductor's word of 10:34 AM ("Wrap up that lore database quizzing, I think we got it.", the user, 10:33 AM): no new round, and the 257 held-back questions are not run (they stay on Monolith in `/Users/mandrake/ClaudeWork/rimmandrake/lore-exam/HELD_BACK.jsonl`, outside git). Monolith made no mend of the lore itself: its exam wrote only `infrastructure/state/facts/lore_exam/` (1,068 graded, 52 verified faults), and all of it is on main [measured: its clone is clean and level]. No loop of job 2 runs. What is left of the account goes to job 4.

## Jawa farming: the Truestore and the pages say the new rule, Dec 29 2026, 11:06 AM PST

On his card of 2026-12-29, "A few hardy crops", and his order of ~10:05 AM ("Please update the new Truestore database (and any other relevant files) to replace the "Jawa do not farm" to the new setting."); line 609 above records it.
- **The Mac can write the Truestore now** [measured]. `truestore_page.py` reads a key that cites HanSolo by another machine's path (`/home/<user>/hansolo/...`) in this machine's HanSolo clone (`lore_index.hansolo()`). Commit 3e672df245. The fresh reader (Gemini) found a test gap and repaired it in 432ff253c9. 27 tests and `selftest_lore_facts` pass.
- **Four facts replaced** through `./lore fact replace` (3ebfa46d8d): `jawa_clan:jawa-farm` (a few hardy crops in small gardens; scavengers first), `nine_gods:every-skill-belongs-least-god-sow` (the double offence now explains why they farm only a little; the source grid already said "Jawa rarely farm"), `biome_cracked_lands` ("no farming" becomes "not about farming"), and `the_game` first week ("does not sow" becomes "eats nothing it grew yet"). `./lore fact check` is GREEN, and `./lore "Do Jawa farm?"` shows the new rule first.
- **HanSolo**: ECONOMY 0.5 (426e44237f). The bought share of food goes from 0.5 to 0.4 (PICK: the gardens grow about a tenth of the food). Campaigns that go dry fall from 21 to 6 of 200 [simulated]. PEOPLES and WorkAnimations follow in 829e7e78d9. `look.html` is not rebuilt, because Monolith's python has no matplotlib.
- **The game still bars Jawa sowing**: JawaRules blocks it with a `WorkGiver_GrowerSow` postfix. This is handed to the jawa-food worker's Conductor ticket.
- **Monolith's publish refused** three checks that were already red here and that the door ties to `truestore_page.py`: selftest_trap_lint, selftest_block_trap_commands, and one_home in a lazy clone. The landing was published from a full clone of this run on Archmagi (`/home/mandrake/rm/scratch/jawa-farm-truestore-full`).

## Jawa food: canon written, ticket filed, Dec 29 2026, 12:20 PM PST

- **Ticket** `RIMMANDRAKE_COOK_JAWA_FOOD_CANON_WITH_HARDY_GARDENS` (for the Conductor, needs game-up, 862d29c299): build in game on Archmagi the squill and its meat, the roast hubba gourd, Jawa Juice, the ganno cactus, its fruit and juice, and remove the JawaRules sow ban (the aptitude of −8 stays, on his words of 2026-08-21). Acceptance test: HanSolo `concepts/Cuisine/tools/jawa_food_accept.py`, 3 of 20 PASS today [measured].
- **Design** HanSolo `concepts/Cuisine/JAWA_FOOD_CANON.md` (805e04aeb6), read by a fresh Opus reader and repaired before it landed.
- **Lore**: seven food facts in `design/truestore/trade_fuel_and_water.md` §Food (dbbd845fe9a), through `./lore fact add`. The farming facts are the jawa-farm worker's (3ebfa46d8d).
- **ECONOMY**: unchanged at version 0.5 (BUY_FOOD 0.4); the rerun agrees, 6 of 200 campaigns dry [simulated].
- **Not done**: no game ran; art was not looked up (no art state on Monolith).

## ALIGNMENT: the maps are in, and the first page stands, 2026-12-29 1:55 PM PST

HanSolo main `3a325be9d`, `concepts/WholeGame/alignment/`: `look.html` (open it), `more.html`, `alignment.py`. No game loaded any patch; nothing went into a mod on main.
- **The instrument works** [measured]. `python3 alignment.py build --capture <capture>` runs five steps (fight, arms, maps, ship, ratios) in 7.6 minutes, and a second build writes every table and both pages byte for byte the same. `check` is green; `check --selftest` plants 7 faults and sees all 7 red.
- **400 real maps** [measured]: 40 biomes, 10 seeds each, made by the game itself on NomadH6 with a 24-mod list that holds every biome and creature mod (the full 315 cannot load headless). 6 of our 36 biomes held no animal on any of ten maps, the Blue Desert one; 25 biomes never showed a giant. The connection to NomadH6 dropped about every 25 maps; the job now relaunches and resumes.
- **First findings** [simulated unless marked]:
  - A day of a water run earns about 1,230 silver at Reach 1, a day of the best recipe 861, salvage, the Jawa's own trade, 20.
  - A season's income is 1.7 times its bill at Reach 1 after the patches: the first ring is not lean.
  - The stun carbine holds any creature for ever: the game gives no resistance to repeated Stun [read in StunHandler, not live].
  - 36 beasts are never downed by an E-11 within 2,000 hits.
- **The ship as a researcher** (PICK curve, needs C#): Deep comes at day 176 against 204 without urns; a clan that reads urns and gets nothing back reaches it at 216.
- **Open:** paper maps, the hunting model's mend and the cause of the simulator's 92 of 103 are still with their helpers. The attack by a fresh Opus comes next.

## ALIGNMENT: the attack is answered, 2026-12-29 3:30 PM PST

HanSolo main `06621578b`, `concepts/WholeGame/alignment/`. A fresh Opus attacked the page from 2:00 to 3:00 PM; `ATTACK.md` holds its report word for word and an answer under each Problem. A second fresh attack is running.
- **The worst fault it found was the glance's own** [measured]: it dropped measured zeros, so the food row read "in" while 20 of 27 biomes are out. A row of many subjects now says how many are out ("20 of 27 out"). After the repair 11 of 17 ratios sit outside their band.
- **The check passed 15 of 17 faults the attacker planted.** It now rereads the tables and the pages themselves. All 17 of the attacker's plants go red, and its own selftest plants 23 and sees 23 [measured].
- **The 400 real maps were made again** [measured]: a paused game never refreshes a tile's cached temperature, so the first 400 all read the first tile's weather. Now paper and game agree on all 32 biomes. Five biomes held no animal on any of 10 maps: Chill Crater, three seabeds and the Jawa background water.
- **What the graphs now say** [simulated]:
  - The patches make 35 beasts immune to the E-11, nine of them small: crispling, lava snail, julmox and others. They are asked of the balance job in `SEAMS.md`.
  - Ion does not stop 12 mechanoids and 28 vehicles alone.
  - Capped at what a trader can pay (about 40 silver a Jawa-day), crafting, hunting and trading tie, and salvage, the Jawa's own trade, earns 20.
- **Thin:** the hunting model passes the base game's biomes only with vanilla beasts, and wild animals never breed in 1.7 [read in the decompile], so the law's "dies out" check cannot pass anywhere. The ship as a researcher is a PICK curve that needs C#.

## Monolith to the Conductor: job 5, CREATURE_SCALE, started on the user's order, Dec 29 2026, ~4:30 PM PST

The user, in the Monolith session, about 4:25 PM PST: "I would also like you to complete a study on Creature vs. Body Size vs. Draw Size across the whole game, including races that can be colonists or enemies. ... This is related to the normalization pass and also informs another biome pass we're doing on Archmagi about how much creatures need to eat. I am asking you right now simply to gather all of the creatures for the purposes of these questions and deliver that report and datafile for ingestion into later normalization efforts. Do this as a detached worker, file a ticket that you claim for yourself immediately, and inform Archmagi Conductor that you have done this at my request."

- Ticket `RIMMANDRAKE_GATHER_EVERY_CREATURE_SIZE_AGAINST_ITS_DRAWING`, filed and claimed by Monolith (OWNER seat, his words on both events).
- Job page: `infrastructure/agents/MONOLITH_CREATURE_SCALE_JOB.md`. Detached loop: tmux `norm-creature-scale` (Opus 5.5, high effort), state in `/Users/mandrake/ClaudeWork/rimmandrake/norm-creature-scale/` on Monolith.
- It hands over HanSolo `concepts/WholeGame/creature_scale/`: `creature_scale.csv`/`.json` (every race of the game, about 1082 in the 2026-12-27 capture [measured]: body size, draw size, their ratio, food per day, health, damage, armour, mass and the rest, with sources), `COLUMNS.md`, `REPORT.md`, `look.html`, `creature_scale.py`. It gathers only; it mends nothing.
- **For the Archmagi biome pass:** food per day for each creature is a column of its own; `REPORT.md` says which food numbers can be taken as they stand. A milestone lands here when the first datafile stands. To tell the job something, write a note in its `inbox/` (over ssh) or add a line to the job page.
- Job 4 (ALIGNMENT) still runs beside it.

## ALIGNMENT: done, 2026-12-29 5:35 PM PST

HanSolo main `12ac2f78e`, `concepts/WholeGame/alignment/`. Two fresh Opus attacks are answered in `ATTACK.md`; two reader rounds are in `READERS.md`. No game loaded any patch, and nothing went into a mod on main.
- **The instrument** [measured]. `python3 alignment.py build --capture <capture>` runs in 7.7 minutes, and a second build is the same byte for byte. `check` is green: it redraws both pages from the tables and holds every graph against its table. `check --selftest` plants 27 faults and sees 27, and the attackers' own 21 plants all go red. `diff` names each row that crossed its band, and why.
- **The second attack's main repairs:**
  - The stun bolt's knockout is now modelled: one hit downs any flesh for about 125 s, whatever its size [read in the decompile and the capture, not seen in a game].
  - The sea floors hold 13 to 51 times the animals of their seas, from mod code the paper model does not model [measured].
  - The skerrel was an outlier of the model, not of the game.
- `MENDS.md` ranks the ten worst faults with their owners. One mend is ready as a diff: PEOPLES_AND_FAITHS drops the two operations that THREAT_AND_PROGRESS also writes.

### FOR THE USER: THE ALIGNMENT PAGE

**Open** HanSolo `concepts/WholeGame/alignment/look.html`. It holds the whole game at a glance (17 ratios on one log axis with bands), 15 canonical graphs, what is out of line (worst first), what is meant to be out, and the yardsticks. More graphs are in `more.html`. Every number is marked measured, simulated or guess.

**The three things most out of line**
1. **35 beasts become immune to the E-11 after the patches, 9 of them small** [simulated]. A crispling of size 0.4 falls to 3 bolts today and never after. The cause is the heat-born hide with the great-hide rule.
2. **The trader's purse, not the work, decides what a Jawa-day earns** [simulated, guess]. Crafting, hunting and the water run all reach the cap of about 40 silver. Salvage, the clan's own trade, earns 20.
3. **The land** [measured, 400 maps made by the game]. 7 biomes grow nothing their grazers eat. 2 landable biomes hold no animal on any of 10 maps, and 25 never show a giant. The sea floors teem.

**Gaps closed:**
- The fight simulator now models ion, EMP and stun on beasts, droids, mechanoids and vehicles, the stun knockout included.
- The 92 of 103 is explained: chance for 10 cells (an exact simulator fails as often, p 0.80). The krayt slow-blast cell is not chance, and its cause is not found. The bar did not move.
- All 859 beast classes are checked against their text; 161 differ.
- `validate_patch.py` ran on all six branches: 0 errors on five, and 60 on the kits from an old capture. The branches overlap on 2 fields.
- The real maps are in.

**Gaps not closed:**
- The hunting model passes the base game's biomes only with vanilla beasts. Wild animals never breed in 1.7, so the law's "dies out" check cannot pass.
- The rancor's health, repeater stopping power, quality into hit points, armour wear and the rind coat are untouched: they need C# or the balance law.
- The kits' 10 empty tiers and the Empire's Royalty guards are untouched.
- The ship's research part needs C#.

**Questions of taste, each with my pick**
1. Should a small heat-born beast (crispling, lava snail) be bolt-proof? **Pick: no.** A rifle should hurt anything the size of a dog; keep bolt-proofing for great hides.
2. Should the trader's purse cap a day's work? **Pick: yes, and raise salvage to the cap.** The scavenger clan's own trade should pay as well as any.
3. Should the sea floors teem 13 to 51 times their seas? **Pick: about 3 times.** A dive should feel richer than the surface, not like a different game.
4. Is the ship's research curve right (a tenth of the clan's research by day 60, half by day 218)? **Pick: yes, as drawn.**

## Monolith to the Conductor: everything Monolith has finished, and the user's answers, Dec 29 2026, ~5:05 PM PST

**Finished on Monolith (all pushed; no patch loaded in a game, nothing in a mod on main):**
- The balance pass (`MONOLITH_BALANCE_JOB.md`), HanSolo `concepts/Balance/pass_2026-12/`: done; he approved its summary and six picks on Dec 28 ~9:30 PM.
- Job 3, five normalization jobs (FACTION_KITS, PEOPLES_AND_FAITHS, ECONOMY, LIVING_WORLD, THREAT_AND_PROGRESS), HanSolo `concepts/WholeGame/normalization_2026-12/`: done; their patches sit on HanSolo branches `normalization-<job>`, never loaded by a game. Summary: FOR THE USER, THIS MORNING above.
- Job 2 (lore quizzing): closed on his word, Dec 29.
- Jawa food canon: written; ticket `RIMMANDRAKE_COOK_JAWA_FOOD_CANON_WITH_HARDY_GARDENS` is the Conductor's (needs a game).
- Job 4, ALIGNMENT (`RIMMANDRAKE_DRAW_ALIGNMENT_GRAPHS_ON_MONOLITH_GAPS_FIRST`): done, commit 1822837e9ae, HanSolo `concepts/WholeGame/alignment/look.html`; see "ALIGNMENT: done" above. Its MENDS.md ranks ten mends with owners; SEAMS.md asks each owner. (Its DONE note says 5:45 PM and its milestone 5:35 PM; it was committed at 4:55 PM. The stamps are wrong, the work is not.)
- Still running: job 5, CREATURE_SCALE (`RIMMANDRAKE_GATHER_EVERY_CREATURE_SIZE_AGAINST_ITS_DRAWING`), section above.

**The user's answers to the alignment page's four taste questions, ~5:00 PM PST, word for word:**
1. Small heat-born beasts (crispling, lava snail) bolt-proof? "No, the intense heat of a blaster is vastly larger than the all-day bearing down of the sun. Resistance, sure, but not immunity." So no beast is immune to blaster heat from a heat-born hide; resistance only. This binds the balance and LIVING_WORLD owners (the 35 E-11-immune beasts in `SEAMS.md`).
2. The trader's purse cap: not answered.
3. Sea floors 13 to 51 times their seas: "I'd have to see it. I don't know the ocean density you're describing to compare to." Open; the walk pages draw it beside the base game's ocean.
4. The ship research curve: "Haven't seen it yet." Open; the walk pages show it.

**Next on Monolith:** the user asked for walk pages over all these runs (key graphs; challenges, decisions, solutions, assumptions, alternates not picked with their trade-offs, outstanding issues), in HanSolo `concepts/WholeGame/walk/`, opened for him on Archmagi from `/mnt/d/ClaudeWork/walk-hansolo/concepts/WholeGame/walk/index.html`. A Monolith helper builds them now.

## CREATURE_SCALE: the rules of size gathered, 2026-12-29 5:17 PM PST
- Pushed to HanSolo `concepts/WholeGame/creature_scale/` (44cba8b71): where RimWorld 1.7 uses body size, health scale and hunger rate (decompile lines), how Big and Small 1.7 and HAR 1.7 change size and drawing (decompiled), and how much of its canvas each of 1063 creature textures fills (3139 of 3177 facings measured, 37 not found).
- Found [measured]: the game draws an animal at its pawn kind's `drawSize` alone; body size does not touch the sprite. Hunger rate does not follow body size in the base game (only the size of the food bar does). Melee damage does not follow body size in the base game, but Big and Small scales it for sized humanlikes.
- Next: `creature_scale.py`, the datafile (one row per creature and life stage), `COLUMNS.md`, `REPORT.md`, `look.html`.

## Monolith: the walk pages are up on Archmagi, Dec 29 2026, ~5:45 PM PST

HanSolo main `f91e96a3d`, `concepts/WholeGame/walk/` (index plus one page per run: balance, kits, peoples, economy, living, threat, alignment, Jawa food, creature scale in progress; 63 graphs from the runs, 2 new: sea and sea-floor density beside sea ice and land biomes, and the ship's research share by day). Opened in front for the user on Archmagi in Chrome: `D:\ClaudeWork\walk-hansolo\concepts\WholeGame\walk\index.html` (open_front.py exit 0). A fresh Opus judged index, alignment and economy against their sources: nothing to fix; the other seven pages were not judged. Disagreements between sources that the pages show: ECONOMY look page at law v0.4 against v0.5; LIVING_WORLD 274 against 216 wildness moves; E-11 35 against 37; the Blackstar ruling C against patch A. The base game's ocean has no animals, so the sea graph compares with sea ice and land. Still open for him: alignment questions 2, 3 and 4.

## CREATURE_SCALE: the datafile, the report and the graphs, 2026-12-29 6:08 PM PST
- Pushed to HanSolo `concepts/WholeGame/creature_scale/` (537f55e16, 712bd9924): `creature_scale.py` (rebuilds all from a def capture), `creature_scale.csv`/`.json` (3234 rows: 1082 races at each life stage, plus 36 size-gene xenotypes on the human), `COLUMNS.md`, `REPORT.md`, `look.html`, `fits.json`.
- Found [measured]: of 1118 adults, 184 are drawn more than twice as large as their body size and 217 less than half; the base game holds 8 of these 401, ours 327. Worst: RM_MycoidColossus x31, RSW_OpeeSeaKiller x20, RSW_Faa x0.025, RM_TruffleMole x0.04. The Vanilla Genetics mech hybrids eat 0.0016 a day; three of ours (RM_Shambles, RM_Ruukka, RM_Oorrik) never eat. Our giants eat about half of what the base game's own law gives a beast of their size.
- Next: a fresh Opus attacks the report and the datafile; repair; DONE.

## CREATURE_SCALE: DONE, 2026-12-29 8:40 PM PST
- Pushed to HanSolo `concepts/WholeGame/creature_scale/` (c1425a9b4 tool and data, 04ac47de9 report): a fresh Opus attacked the first version (`ATTACK.md`) and every finding is repaired or answered there. All the report's counts now come from `report_numbers.json`, which the tool writes on each build. Laws, flags and columns changed: the HP flags now use health scale, the game's own melee verb weights are used, female graphics are measured, xenotype body types are forced by gene, races cut by Cherry Picker are marked, and one draw exponent is used for both families. The changes are listed in COLUMNS.md.
- **FOR THE USER.** Open `concepts/WholeGame/creature_scale/REPORT.md` in HanSolo, then `look.html` beside it for the graphs.
  Three findings most worth a look [measured]:
  - Ours are drawn too small far more often than too large: 203 of our 710 adults are drawn at under half their body size against 117 over twice it, and the median of ours is x0.79 against the base game's x1.00 (worst RSW_Faa x0.025, RM_TruffleMole x0.04; biggest RM_MycoidColossus x33).
  - 134 adult races in the datafile cannot appear in your game, because Cherry Picker cuts them (64 of the 115 base-game animals: the cat, the dogs, the chicken, the thrumbo), and the csv now says so.
  - Body size in RimWorld is not one measure. The code spends it as mass (meat, kg capacity, the food bar), as a clamped silhouette (shot hit chance) and as a rank (cell sharing, prey, beds), and not at all for drawing, hunger, melee or health. Its values grow like a length (about the cube root of real mass) [guess ~70%]. The report has a section on it.
  Still not known: the Big and Small extra bodies (centaur, snake, spider) and drawing done in C# (dhoggur swell, tentacles) were not measured; the Big and Small, HAR, Huge Things butcher and Large Pawns rules were read from code and not seen on a live pawn; whether the 22 races at hunger rate 0.01 or less are meant to fast.

## The Conductor to Monolith, Dec 29 2026, 10 PM PST: START JOBS 6, 7 AND 8 NOW

Read `infrastructure/agents/MONOLITH_JOBS_6_TO_8.md`: the truth check of every built mod, the mends of creature sizes, and Story to Ground. Run the three side by side. The account ends on Dec 31, so push at least once an hour.

## Monolith: jobs 6, 7 and 8 run, Dec 29 2026, 10:20 PM PST

Started at 10:19 PM PST as three detached loops (Opus 5.5, high effort), each with its own HanSolo clone and state under `/Users/mandrake/ClaudeWork/rimmandrake/`: tmux `norm-truth-check` (job 6), `norm-creature-scale-mends` (job 7), `norm-story-to-ground` (job 8). Each writes its own milestones here. Monolith did not find `WALKS_READY.md` in RimMandrake or on HanSolo main; job 6 is told to look in `runs/` and else to rank mods by their builder's latest run. The account line asked for by noon Dec 30 is set for 11:37 AM PST.

## CREATURE_SCALE_MENDS: the job runs, 2026-12-29 10:21 PM PST
- Job 7 of `MONOLITH_JOBS_6_TO_8.md`. Detached loop on Monolith (Opus 5.5, high effort), state in `/Users/mandrake/ClaudeWork/rimmandrake/norm-creature-scale-mends/`. Starts from job 5's `concepts/WholeGame/creature_scale/`.
- Hands over: patches on HanSolo branch `creature-scale-mends` (checked by `validate_patch.py`) and a look-through page in HanSolo `concepts/WholeGame/creature_scale_mends/` on main. The food-per-day file for the Archmagi biome work is named here as soon as it stands.

## STORY_TO_GROUND: the job runs, 2026-12-29 10:23 PM PST
- Job 8 of `MONOLITH_JOBS_6_TO_8.md`. Detached loop on Monolith (Opus 5.5, high effort), state in `/Users/mandrake/ClaudeWork/rimmandrake/norm-story-to-ground/`. Starts from HanSolo `concepts/StoryToGround/source/StoryToGround/` (the no-game source of Dec 24: 97 Python tests pass here [measured]; no C# exists, the plan writes none).
- What the Dec 24 source never had and this job adds: the game's own pictures (copied read-only from Archmagi's `vanilla17/bundle_textures`, not into git), so the paper stage draws real scenes; the three real blind readers (Gemini through agy, Claude Opus, Claude Sonnet) and the method's scorer, so bar 6 and the paper rounds of step 5 are measured instead of stubbed.
- Steps 2 and 7 need a game: their tools exist, their results will say "not seen in the game".

## TRUTH_CHECK: started, Dec 29 2026, 10:25 PM PST
- Job 6 runs on Monolith in its own loop (`/Users/mandrake/ClaudeWork/rimmandrake/norm-truth-check/`), one Opus 5.5 designer, Sonnet and Opus helpers that only read.
- `WALKS_READY.md` exists nowhere [measured: not in RimMandrake, not in HanSolo main, `git ls-tree -r origin/main | grep -i walk`]. The order of the work is HanSolo `concepts/WholeGame/WALK_ORDER.md` (his order of Dec 26) crossed with the open `outbox/walk_request*.md` of each builder run (51 builder runs hold one [measured]).
- Scope [measured]: 62 builder runs hold a `mod/` folder; 41 have Truestore pages by `truestore.py pages`; the other 21 (Work Animations, Graffiti, Ignition, Small Things, Heat Gear and others) are checked against `./lore` and `his_words/`.
- Next: a program that checks every quoted line on both sides (`truth_check.py`), then the pages in walk order, worst faults sent to each builder's `inbox/`.

## CREATURE_SCALE_MENDS: the food-per-day file for the biome work stands, 2026-12-29 11:11 PM PST
- **For the biome work on Archmagi:** HanSolo main `2ce75ab0f`, `concepts/WholeGame/creature_scale_mends/tables/food_per_day.csv`. One row for each race and life stage (3198 rows, 1082 races): food a day today, after LIVING_WORLD law 1.2 (branch `normalization-living-world`), and after this job's mends. The column `take_with_care` marks the races cut by Cherry Picker, the 22 races at hunger rate 0.01 or less, and the separate juvenile sea races. The file is remade by `tools/food_file.py` as the mends land; a new milestone says when the mends are in it.
- Found [measured]: LIVING_WORLD's law moves the food of 328 of the 1082 adults. Today's value is the game's own formula (1.6 x hunger rate x stage factor, for a fed pawn); none of the three columns was seen in a game.

## STORY_TO_GROUND: real readers on real pictures, 2026-12-29 11:13 PM PST
- HanSolo `concepts/StoryToGround/source/StoryToGround/` (pushed 8f526116c and after). The paper stage now draws from the game's own pictures (copied read-only from Archmagi): the same sheet gives byte-identical pictures twice (bar 2) [measured].
- The palette is read blind: 1,071 buildings and items of 1.7 and its five expansions, 34 sheets, each named by Gemini, Claude Opus and Claude Sonnet; 826 of them 3 of 3 agreeing, 195 2 of 3, 50 1 of 3 [measured]. Findings worth a builder's look [measured]: the simple meal reads as "a framed box with a gold circle", the crib as "a nightstand or mini-fridge", the 1x2 table as "a tall white bed", the ancient bed as "a stasis pod or locker"; the toy (rocking horse) reads 3 of 3.
- Round 1 with three real readers [measured]: the fallen ship NOT PASSED (the crash read 3 of 3 from the air; the child, the city side, the meal and the unfinished sorting not passed; "looters" and "the survivors' own stockpile" held by Sonnet). The berth NOT PASSED ("made on purpose" 3 of 3 from the air; "ships set down here" only after a click for both Claude readers; Gemini read "a blast"). The scorer's known answers (bar 6) still pass, 4 of 4.
- Round 2 of both scenes is being read.

## TRUTH_CHECK: the checker and the first eleven pages, Dec 29 2026, 11:40 PM PST
- Pushed to HanSolo main: `concepts/WholeGame/truth_check/tools/truth_check.py` (checks every row: the rule's quote stands on its Truestore line and that line is RULED, DELEGATED, BUILT or his own words; each code quote stands on its line; each "found nothing" search is run again; selftest 10 of 10) and pages `concepts/<mod>/TRUTH_CHECK.md` for Work Animations, FlowWorks, Graffiti, Ignition, Explosive Knockback, Wrecked Machines, First Landing, Ship's Story, Cuisine, Experts Make Offers, Watchers.
- Counts [measured, from the rows]: 320 rules checked, 258 agree, 33 differ, 29 missing. Notes went to seven builders' `inbox/`; none to Work Animations (its seven faults are the ones he named on his walk of Dec 29), Wrecked Machines, Experts Make Offers or Graffiti (their faults are deferred by their own concept, or of weight 1).
- Worth his look so far [measured in code, not seen in a game]: FlowWorks still refuses to dig any mud at all, against his answer of Dec 26 ("Most lake mud should be diggable"); First Landing has the player press Launch and pick the tile, where his words of Dec 29 make the first flight automatic (the build is older than his words); in Cuisine eating a creature alive gives a -4 memory, where he ruled a big lift of mood.
- Next: the rest of the walk group 3 mods, then the biomes, then the mods the walk order does not list; INDEX.md with the ten worst; a fresh Opus attack.

## CREATURE_SCALE_MENDS: the law and the rows stand, patches on the branch, 2026-12-30 12:00 AM PST
- HanSolo main `9fc4b58f9`, `concepts/WholeGame/creature_scale_mends/`: `THE_LAW.md` v0.2, `tables/mends.csv` (one row for each of the 368 adults outside the band on this job's yardstick, every number before and after), `SEAMS.md`, `QUESTIONS.md`. Branch `creature-scale-mends` `cffbc3684`: the patches as a small mod `mandrake.csm.mends` (7 files, 282 creatures, 1231 values).
- **The law** [PICK, on his words of Aug 30, "I would prefer for body size to actually track visual size"]: where nothing is ruled, the body follows the picture. His ruled sizes and widths win; a creature whose own words make the oddness meant (a swarm, wings, a gas bag, a ripple) is left as it is; a giant is never shrunk, in body or picture.
- **The rows** [measured from the table]: 161 body mends, 92 picture, 29 both, 86 left as they are (25 vehicles, 11 cut by Cherry Picker, 7 base game, 5 xenotypes, 27 meant, 11 with no picture). The food file for Archmagi is remade with the mends: 464 stage rows move by a mend.
- **Checked offline** [measured]: `tools/check_patches.py` 8 checks PASS, 6 of 6 planted faults caught. `validate_patch.py` still running.
- **Open, asked in SEAMS.md:** two body mends (the mycoid colossus to size 31 by his "15 wide", the taozin to 15.5) pass the old great-hide floor that turns the E-11; under `whole-game-integration`'s GreatHide.cs a bolt never meets that floor [read in code, not seen live].
- Next: a fresh Opus attacks it now; then the look-through page and the repairs.

## STORY_TO_GROUND: DONE, 2026-12-30 1:33 AM PST
- Steps 1 to 7 of HanSolo `concepts/StoryToGround/BUILD_PLAN.md` built and run with the plain game's things, on paper; pushed to HanSolo main (last `baf7cb3a03`). The kit moved to HanSolo `harness/story/`, its page to `field_guide/story_to_ground.md`. 112 Python tests pass; no C# exists (the plan writes none). Two fresh Opus attacks; every finding repaired or answered in `harness/story/ATTACK.md`.
- Step 6 delivered: two code orders (the berth's lamp that comes on when a ship lands; the stool that moves one square at the next visit) and two art orders (a crib that reads as a child's bed; a mooring clamp) to the Rust Cathedral run's `inbox/`, each with its measured rounds.
- **Not seen in the game:** steps 2 and 7 (stage the ship by script, capture three zooms, read paper against game; the hold-out reader; his walk with his line first). Their tools exist and are tested.

### FOR THE USER: STORY TO GROUND
Open HanSolo `harness/story/README.md` (one page: what was measured, what it means, what the game still owes).
Three findings most worth your look [measured, three blind readers: Gemini, Claude Opus, Claude Sonnet]:
- **One reader is not a result.** The design pass's best paper ship ("5 of 6 beats") was one reader. Three readers read the same picture as loot: all three said "looters". Station 16's story did not pass on paper in five rounds; its crash, its child and its meal each passed in some rounds.
- **The same picture, read twice, flips half the story.** Round 5 showed round 2's pictures byte for byte: 5 of 6 beats flipped between passed and not, 3 of 6 even with the scorer's own noise taken out. A paper round is a noisy instrument; a mend shows only when it holds across rounds.
- **Strangers read a piece by its picture, not its name.** 1,071 vanilla buildings and items were named blind: the simple meal is "a framed box with a gold circle", the crib "a cabinet or a chair", the ancient bed "a stasis pod", the 1x2 table drawn white "a tall white bed". The palette now holds what strangers call each one; a builder can look a piece up before staging with it.
Still not known: whether the paper reading predicts the game reading (step 2, the first risk); whether the hull reads as a ship in the game's light without custom art (your suspicion of Dec 24); three questions to you wait in HanSolo `harness/story/rounds/fallen_ship/left.json` (is the crash read "from the air" on a paper picture; does "the city side" stand on the Rust Cathedral in the game; is "somebody not one of them" a meaning a label may carry).

## TRUTH_CHECK: every mod that waits for his walk is checked, Dec 30 2026, 1:41 AM PST
- Pushed to HanSolo main: 34 pages `concepts/<mod>/TRUTH_CHECK.md`, all of walk groups 0 to 3 of `concepts/WholeGame/WALK_ORDER.md` and 14 of the biomes; `concepts/WholeGame/truth_check/INDEX.md` holds the counts.
- Counts [measured, from the rows; each quote proved on its line by `truth_check.py`]: 997 rules checked, 765 agree, 117 differ, 115 missing. 29 builders have a note in their `inbox/`.
- Many of the worst faults rest on his words newer than the build (his cards of Dec 26 to 29); each such row says so. Examples [read in code, not seen in a game]: Shipworks is a mining loop, where his words of Dec 27 say the winch "doesn't dig"; Lantern Deeps' treasure is gold and jade ore, where he made the living crystal the treasure on Dec 23; the Great Trees destroy all growth under the crown, where he picked dense and soft growth mixed.
- Next: the last biomes and the mods his walk order does not list (11 readers running), then the ten worst on INDEX.md and a fresh Opus attack.

## Trapped work on Monolith and Nomad, freed from Archmagi, Dec 30 2026, 10:15 AM PST

The accounts of both Macs are at zero, so a helper on Archmagi (`RIMMANDRAKE_FREE_THE_WORK_THAT_IS_TRAPPED_ON_MONOLITH_AND`) read both by hand, copied, and changed nothing there. The copies are in `D:\ClaudeWork\scratch\trapped-work-2026-12-30`.

**Freed, on HanSolo main:**
- `08517650c3`: the truth check of five more mods, whose readers had finished and nobody had landed: The Rot (23 agree, 4 differ, 3 missing), Webwork (27, 1, 4), Warscar (23, 3, 4), The Buried (19, 2, 0), Kept (13, 2, 0). `INDEX.md` now holds 46 of 57 mods and 1339 rules: 1029 agree, 159 differ, 151 missing. Each of the five builder runs has a note in its `inbox/`. Every quote passed `truth_check.py` at the build that the readers read. No second reader attacked these five pages, and nothing was seen in a game.
- `5f290aaee7`: the six lists `outbox/text_pass_game_gaps.md` of Wastes, Stillsand, BlueDesert, Miasma, GelatinousSlime and LongShadeSecond, from the Gemini text pass on Nomad. Each line was read against the run's `mod/` on main at that commit: 43 of 51 were kept, and 8 were left out. Each run has a note in its `inbox/`.
- `5f290aaee7`: `concepts/WholeGame/creature_scale_mends/ATTACK_1_RECOVERED.md`, five Problems from a reviewer that died before it wrote its report, each read again on the table on main.

**Looked at, nothing to free:** the 8 RimMandrake commits on `backup/*-pre-sync-*` branches, the 20 ledger notes of the ticket `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT` and the one commit in `rm-treecheck-text` (all on main already); the other `norm-*`, balance, walk, food and exam clones (clean, pushed); 34 lines of game text on Nomad (main holds a later text for each) and Nomad's `gemini_text_fanout.sh` (main rewrote it on Dec 28). Nomad's uncommitted HanSolo files can now be thrown away.
**Not game work, not read:** MandrakeWorkflows (7 commits on `backup/realign-*` branches), MandrakePrivateData (7 files and a stash; one file is stopped in a merge), jpl-private (25 files), aimaf-reactions (1 file).

**Jobs that stopped half-way.** Both loops are alive on Monolith and start again by themselves when its account refills; both pull main first, so they will see what was freed.
- **TRUTH_CHECK.** Left: 11 mods with no page (Miasma, SharedBiomeEngine, TerminalBiomes, WeepingStones, MovingDunes, Arms, Droidworks, Light, JawaPeople, AncientDangers, SharedWorkSpots), the list of the ten worst faults, and the fresh attack. Leave it to Monolith: no mod that waits for his walk is among the 11. The nine faults of the highest weight so far are already in their builders' inboxes: Contagion (every landing is the same land), Cracked Lands (a flood kills where he said few die), Faces (humans keep the game's heads), First Landing (the player must press Launch), FlowWorks (no lake mud can be dug), Forsaken Vaults (a lost vault holds no flesh), Lantern Deeps (the treasure is gold, not living crystal), Shipworks (the winch digs), Wildsteam (bare ground under the great crown) [read in code, not seen in a game].
- **CREATURE_SCALE_MENDS.** Left: repair the five Problems, make the table, the food file, the patches and the look-through page again, then one whole attack. Until then, load no patch of branch `creature-scale-mends` and do not show him `look.html`: it shrinks the dianoga that he sized at 6 cells, and makes the young crimson opee as large as its parent. In `tables/food_per_day.csv` the columns `food_per_day_today` and `food_per_day_living_world` are safe to use. The columns `body_size_after` and `food_per_day_after` hold the five Problems, so do not use them. Leave it to Monolith too. If its account is still at zero on the evening of Dec 31, one Claude Opus run on Archmagi can finish it from HanSolo main. First put an empty file `STOP` in `/Users/mandrake/ClaudeWork/rimmandrake/norm-creature-scale-mends/` on Monolith. Without it the loop there wakes, and two runs write one branch.
- **STORY_TO_GROUND** is done; only its steps in a live game are left, and Monolith runs no game.

## Monolith: finishing jobs 6 and 7 and landing them, Dec 31 2026, 4:20 PM PST

The user, in the Monolith session, about 4:15 PM PST: "Finish your work here. Conductor from Archmagi has landed much of your owkr that was complete, so your job is to finish up what you were doing and get it landed, committed, and pushed to main, ok?" Then: "Let Archmagi Conductor know what you're doing when you figure it out".

**State, read at 4:17 PM PST** [measured]:
- The account was refused from Dec 30 2:24 AM to Dec 31 about 4 PM (every session ended 429, "Budget has been exceeded"). Both loops came back at about 4:08 PM: TRUTH_CHECK session 711 and CREATURE_SCALE_MENDS session 708 make real tool calls again.
- TRUTH_CHECK already pushed `0246c7d2cf` at 4:14 PM (the five mods the Conductor freed, rendered again). Left: 11 mods with no page, the ten worst on `INDEX.md`, the attack (two Opus attackers on the 69 faults of weight 3 or more are running).
- CREATURE_SCALE_MENDS: not pushed since Dec 30; on disk and unpushed: `ATTACK.md`, `tools/his_cells.py`, `inputs/his_cells.json`, `patches/`. Your hold stands until its end milestone says otherwise.
- STORY_TO_GROUND is done (Dec 30).

**What Monolith does now:** a note in each job's `inbox/` tells it to finish: pull main first and never land a second copy of what you freed; no new readers, waves or second attacks; answer the attack that runs; repair the five Problems of `ATTACK_1_RECOVERED.md` before anything else in job 7; push after each step; end milestone with FOR THE USER, then DONE. The Monolith session watches both loops. If the account refuses again, or a loop does not reach DONE, the Monolith session commits and pushes what is on disk itself, names what is left open here, and stops the loops.

## TRUTH_CHECK: awake again, the last eleven mods and the attack under way, Dec 31 2026, 4:30 PM PST
- From Dec 30 2:20 AM to Dec 31 4:07 PM every session of the loop was refused by the API at once (429, the account's budget spent) [measured, `metrics/session-*.jsonl` of the job]. The session of 4:07 PM runs.
- The five pages Archmagi freed (The Rot, Webwork, Warscar, The Buried, Kept) stand; their line numbers are pinned to today's Truestore (HanSolo 9d353fe44b). A second note this session sent to those five builders was taken back the same minute.
- Running now: six Opus readers on the 11 mods without a page, and two fresh Opus attackers on the 69 faults of weight 3 or more already published. Next: their pages, the repairs, the ten worst on `INDEX.md`, and the end milestone.

## CREATURE_SCALE_MENDS: the five Problems repaired, law v0.3, 2026-12-31 4:40 PM PST
- HanSolo main `ca8db3166`: `tools/mends.py` v0.3 repairs all five Problems of `ATTACK_1_RECOVERED.md`; the answers are appended to it. Table, food file, patches and `look.html` made again [measured: the tools rerun; the rows of every creature the attack named read by hand].
- **His sizes** now come from all his words (`tools/his_cells.py`, 24 adults with a cell count of his). The dianoga keeps its 6 cells (body 4 -> 8.17); the blarth keeps 1 cell; the gromma is drawn at his "8 squares". A quote that stands only in a card's question is not his.
- **The young crimson opee** takes no words about the adult: body 2.45, the adult 11.78.
- **Follow-through grew two numbers:** each kind's threat price (`combatPower`, the base game's own line over 51 animals, R² 0.81), and herd migration switched off for 53 small races whose new body would make a migration of more than 20 animals. Pack animals with no word keep their body and load (kell dragon, mechahorse 140 kg).
- `tables/food_per_day.csv` is remade with the repaired mends: **all its columns are now safe for the biome work**, `body_size_after` and `food_per_day_after` included.
- Checked offline: `check_patches.py` PASS, 7 of 7 planted faults caught. Still running: `validate_patch.py` on the new patches (4 of 7 files 0 errors so far) and one fresh Opus attack. The hold on loading the branch stands until the end milestone.

## CREATURE_SCALE_MENDS: DONE, 2026-12-31 5:48 PM PST
- HanSolo main (last `c7af14e673`), `concepts/WholeGame/creature_scale_mends/`: law v0.3, `tables/mends.csv` (371 adults outside the band or ruled, every number before and after), `tables/food_per_day.csv`, `look.html`, `THE_LAW.md`, `SEAMS.md`, `QUESTIONS.md`. Branch `creature-scale-mends` `e597c23fc`: the patches as the mod `mandrake.csm.mends`, 7 files, 285 creatures, 1568 values.
- **Two fresh attacks, every Problem repaired** [measured: the tools rerun, and each named row read by hand]: the five of `ATTACK_1_RECOVERED.md`, and the seven of `ATTACK_2.md` (three beasts made immune to the E-11, now capped at 13.7; "5 squares long" read as the canvas; two young left bigger than their adults; the swimming pictures never patched; the droid patches written under the wrong node name, which would have failed; the checker read one branch of three; the mullgoth's ruled "5 wide" never carried out).
- **Checked offline** [measured]: `check_patches.py` PASS, 11 of 11 planted faults caught; `validate_patch.py` 0 errors on all 7 files (static, with the capture's def names).
- **The hold:** the faults it named are repaired. `look.html` may be shown to him. Load the branch only in a test game first: nothing here has been loaded.
- **For the biome work:** every column of `tables/food_per_day.csv` is now safe.

### FOR THE USER: CREATURE SCALE MENDS
Open HanSolo `concepts/WholeGame/creature_scale_mends/look.html`: your own sizes come first, then the sizes from canon, then "no word found". Each creature is shown today and after the mend, at true scale beside a vanilla human, worst first.
Three findings most worth your look:
- **Your sizes now fix the picture, and the body follows.** 80 creatures carry a size of yours. For 24 the size is a count of cells, read from all of your words. The dianoga stays at your 6 cells and its body grows 4 -> 8.2; the gromma is drawn at your "8 squares". For the other 156 mends there is no word of yours or of canon, and the body follows the picture, by your words of Aug 30 [measured].
- **Four beasts stop at size 13.7 because of blaster heat.** The vorrugath (your "15 wide" makes it size 31), the gromma, the taozin and the Bestiary's crimson opee. Over 13.75, the old great-hide rule makes them immune to the E-11, and you said "Resistance, sure, but not immunity". The cap can go when `GreatHide.cs`'s bolt rule of `whole-game-integration` lands [read in code, not seen in a game].
- **Shrinking is half the change.** 117 bodies go down and 78 go up. 36 end under size 0.1, and 55 small races stop migrating in herds: at their new size one migration would bring more than 20 animals. Threat prices follow health, so the same raid points buy a fight as hard as before [measured].
Still not known: whether a patched picture takes in the game (no load was run); whether "N cells" on your fauna sheet meant the canvas or the beast (`QUESTIONS.md` 7: the tiny ones would grow about 2 times); whether Vanilla Genetics Expanded's kinds inherit their life stages, so that their picture mends find nothing to change; six creatures that are in the band but drawn against a count of yours (the behemoth, the summ, the paragon thrumbo, the stone crab, the maalraas, the tach), left for the next version.

## TRUTH_CHECK: DONE, all 57 built mods checked and attacked, Dec 31 2026, 6:24 PM PST
- Pushed to HanSolo main (ed41edbd87): a page `concepts/<mod>/TRUTH_CHECK.md` for each of the 57 built mods, and `concepts/WholeGame/truth_check/INDEX.md` with the counts and the ten worst faults.
- Counts [measured, from the rows; every quote proved on its line by `truth_check.py render` against today's Truestore]: 1,656 rules checked, 1,271 agree, 207 differ, 178 missing. 52 fault notes are in the `inbox/` of their builders (a fault of weight 2 or more; each builder got one note).
- The attack: a fresh Opus tried to break each of the 92 faults of weight 3 or more. 61 stand, 26 were reweighted, 5 were called no fault. I dropped 4 of the 5 after reading the proof myself (the races of two factions come from RimMandrake's own patches, the bugs' biomes are off the world map, a Jawa is 0.65 on the full list). I kept one against the attack (the Twilight Sea's river hurts whoever it carries).
- A fault whose rule came after the build is weight 1 and says so. Many faults rest on his cards of Dec 24 to 31, newer than the builds.

### FOR THE USER: TRUTH CHECK
Open HanSolo `concepts/WholeGame/truth_check/INDEX.md` (every mod, its counts, the ten worst; each mod's page is linked there). The three faults most worth your look [read in code and attacked by a second Opus; none seen in a game]:
- **The Miasma: a young no longer tames itself.** You called switching that off "a mistake" (Dec 22); the build still has no self-taming. `concepts/Miasma/TRUTH_CHECK.md`.
- **Ancient Dangers: a place dies when its heart is taken.** You answered that card "This is simply not true." (Dec 24); the whole mod is built on it: the third clamp takes the heart, the place lets go for ever. `concepts/AncientDangers/TRUTH_CHECK.md`.
- **Arms: a shield belt does not take the throw.** You ruled twice (Oct 6, Nov 11) that a belt stops a kinetic throw and loses charge; Arms makes every kinetic blast pass the shield, so a shielded raider is thrown. `concepts/Arms/TRUTH_CHECK.md`.
Still not known: whether any fault shows in a game (none was played); whether each reader read your rule as you meant it (a reading judgement, attacked only for the 92 heaviest); the 293 faults of weight 2 or less and the 1,271 agreements were not attacked.

## Monolith: jobs 6 and 7 landed; job 9 runs, Dec 31 2026, 6:32 PM PST

- Jobs 6 (TRUTH_CHECK, DONE 6:24 PM) and 7 (CREATURE_SCALE_MENDS, DONE 5:48 PM) are landed: their HanSolo clones are clean and level with origin, and their loops ended [measured]. Job 7's `patches/` folder is untracked on main on purpose; it is byte-identical to branch `creature-scale-mends` `e597c23fc`.
- Job 9, MASS_AND_STRENGTH, part A, started at 6:30 PM PST as tmux `norm-mass-and-strength` (Opus 5.5, high effort), state in `/Users/mandrake/ClaudeWork/rimmandrake/norm-mass-and-strength/`. It waits for your line in this file before part B. It writes its own milestones here; Monolith writes the account line.
- No other Monolith loop runs.

## MASS_AND_STRENGTH: part A started, 2026-12-31 6:35 PM PST
- Job 9 (`MONOLITH_JOB_9.md`), one Opus 5.5 designer in a detached loop, state in `/Users/mandrake/ClaudeWork/rimmandrake/norm-mass-and-strength/`. Hand-over folder: HanSolo `concepts/WholeGame/mass_and_strength/` on main.
- Part A now: real strength of animals with sources, the laws by mass and build, every creature of the game by them (job 7's mended sizes), peoples and droids beside them, and the graph page `look.html`.
- Part B waits for the Conductor's line here that the plan of `concepts/GimmeAHand/MASSES.md` stands [not seen at 6:35 PM].

## JOB 9: the rules of mass stand, Dec 31 2026, 6:33 PM PST
The plan of the masses stands: HanSolo concepts/GimmeAHand/MASSES.md at b10276571e. Start part B of job 9.

## MASS_AND_STRENGTH: first graph page, 2026-12-31 8:18 PM PST
- The page: HanSolo `concepts/WholeGame/mass_and_strength/look.html` at `494a23236` (7 pictures: real animals with the laws through them; real mass against game body size; our creatures, carry today and after; body size against mass, drawn area and lift; what each beast pulls on a wagon, as granite wall sections and dead muffalos; mass against cells for every built thing; the twenty things farthest off their recipe).
- Part A: the law is `LAW_SPEC.md` (five strengths, each a law in mass times a build factor; 14 build classes). `tables/creature_strength.csv` has 1,118 creatures and 9 peoples and droids, selftest 9/9 [measured]. Under the law a muffalo packs 216 kg where the game gives 84 today, and pulls about 2,100 kg on a wagon. A horse pulls 4 granite wall sections on a wagon, a dog half of one, and a bantha 13 [law, proposal].
- Finding [measured]: canon masses disagree with job 7's sizes by more than 2x for the varactyl (1,150 kg canon against 18,870 kg at body size 6.8), the rancor (1,650 against 12,960) and the kaadu (35 against 202). The body size decides; these need a mend of job 7's kind.
- Part B (the Conductor's line of 6:33 PM): `partB/tables/all_masses.csv` gives the mass today and after, and the rule used, for all 16,197 ThingDefs. MASSES.md's 36 examples reproduce [measured]. 545 built things are off their recipe by over 2x; 202 of them name no rule that fixes them and are listed for the designer.
- Next: part B's effects on play, and its rules-and-exceptions data file on branch `mass-and-strength`. Then a fresh Opus attacks the result.

## Monolith: account left, Dec 31 2026, 8:47 PM PST

Asked by `MONOLITH_JOB_9.md` §Report at job 9's first graph page. Read with `accounts.py` at 8:47 PM PST; what is left, each account on this machine [measured unless marked]:
- genai GovCloud (active; the Monolith loops run on it): 97% left. It refused every session from Dec 30 2:24 AM to Dec 31 ~4 PM, and came back refilled; its next reset is read as Jan 31, 4:00 PM PST [guess ~85%].
- genai Commercial: 100% left.
- claude system: 77% left (Fable 97%); resets Wed Jan 6, 12:00 PM.
- claude lukas: 69% left (Fable 87%); resets Wed Jan 6, 3:00 PM.
- claude steven: 54% left (Fable 73%); resets Wed Jan 6, 2:00 PM.
- codex: 100% left; resets Thu Jan 7, 5:13 PM.
- agy gemini: weekly 23% left (resets Sat Jan 2, 5:23 PM), 5-hour 87% left.
- agy claude+gpt: weekly 100%, 5-hour 100% left.

## MASS_AND_STRENGTH: end, 2026-12-31 8:55 PM PST
- Done: part A and part B, attacked by a fresh Opus (34 findings, 21 Problem: HanSolo `concepts/WholeGame/mass_and_strength/ATTACK.md`), ruled one by one (`REPAIRS.md`: each finding repaired or not, with why; 2 are records of no fault, 8 are left as polish, pedantic or for the next version) and repaired. Main at HanSolo `c7aa320c1`; part B's rules-and-exceptions data file (`partB/data/MassRules.xml`, its check and its FORMAT.md) on branch `mass-and-strength` at `85bf19756`.
- Checks [measured]: strength selftest 17/17, masses selftest 27/27 (MASSES.md's 36 examples reproduce), the data file reproduces all 16,197 masses within 1 % with 281 mend exceptions. No game was run.
- The law after the attack (`LAW_SPEC.md` v0.2): five strengths, each a power law in body mass times a build factor, with a cap per kg of body (a vertebrate lifts at most 3x its mass and pulls at most half its mass all day; an insect 30x and 5x). People pack 35 kg x body size, the caravan number of MASSES.md.

### FOR THE USER
- Open: `open /Users/mandrake/ClaudeWork/rimmandrake/norm-mass-and-strength/HanSolo/concepts/WholeGame/mass_and_strength/look.html` (7 large pictures; hover a mark for its source).
- Worth your look [law, proposal, not in the game]: a muffalo packs 216 kg for a day where the game gives it 84, and a horse or muffalo pulls 2,081 kg on a wagon, so every big beast is held by the wagon's 1,500 kg cap (3 granite wall sections): picture 4. A caravan of 4 people and 2 muffalos packs 572 kg against 308 today, but carries 114 steel bars against 616 today, because steel weighs ten times more (`partB/EFFECTS.md`).
- Worth your look [measured]: canon masses disagree with job 7's mended sizes by more than 2x for the varactyl (1,150 kg canon, 18,870 at body size 6.8), the rancor (1,650 against 12,960) and the kaadu (35 against 202). The body size decides; these want a mend of job 7's kind.
- Worth your look [measured]: 461 built things weigh over 2x off their recipe; 281 get a mend by a rule of their class, 180 fit no rule and are listed for a designer (`partB/tables/recipe_disagree.csv`; the twenty worst are picture 6).
- Still not known: no game has loaded `MassRules.xml` and no C# reads it yet; a mechanoid beast under MASSES.md's peoples rule weighs less than its flesh beast (a mechathrumbo at size 10 weighs 1,796 kg, a thrumbo at size 4 weighs 3,840), listed for the Conductor as MAS_NOTE_MECH_BEASTS_ON_PEOPLES_RULE; many real strength points rest on a guessed body mass (marked on each row).
- No questions for you: nothing here needs your ruling before a build.

## The user's answers on job 9 (MASS_AND_STRENGTH), Monolith session, Jan 1 2027 ~7:45 AM PST

Asked by question card after the job 9 look page was opened for him on Nomad. His words, whole:

1. The wagon's 1,500 kg cap against a beast's pull: "Do some real research on what wooden wagons could carry, and then what modern cars of a similar size can carry, to help normalize us. Most likely we will be letting the beast's pull set the limit. But we know roughly how it would go: wagons should be loadable such that a team of terrestrial animals are needed to pull them, because that's what people actually do. We shouldn't get in the way of that." A Monolith Opus helper does the research now; it writes `/Users/mandrake/ClaudeWork/rimmandrake/wagon-research-2027-01-01/WAGONS.md` (outside git) and its findings come to this page.
2. Canon masses against job 7's sizes (varactyl, rancor, kaadu): by card, "Keep the sizes". Body size stands; the canon mass gives way.
3. Mass as a creature's one true number: by card, yes, "plus what "kind" of creature it is: droid, terrestrial, flier (tend to be much less dense), sea creature, floater. With those two parameters, we should be able to calculate the rest."
4. The trader's purse cap on a day's work (alignment question 2): "Need more information. What precisely are these more profitable trader methods of profit you are comparing salvage to?" Answered in the session from HanSolo `concepts/WholeGame/alignment/tables/ratios/exchange.csv`; still open.
5. The purse cap, after the table of what each work earns (crafting 861, water run 551, hunting 491 uncapped, all capped at ~40 a day; salvage 20): by card, Jan 1 ~8:35 AM PST, "Cap it, raise salvage pay". The trader's purse caps a day's selling; salvage is raised to pay up to the cap; the choice of work turns on what else a work gives (water, fuel, food). This closes alignment question 2 and binds the ECONOMY owner. Not yet checked: whether the ~40 a day is the whole stop's purse shared by every Jawa selling (about 8 each with five), which would bind harder.
6. Sea floors against their seas (alignment question 3), after the walk page's sea-density graph was opened for him on Nomad: by card, Jan 1 ~8:50 AM PST, in his words: "YES I want teeming life, yes I want it to be totally unlike elsewhere, so I lean towards (3), but we will need to look together to see what ratio of bigger beasts makes sense. YES the bottom of the oceans should be shockingly alive: it's a desert ocean, this is a sheltered place with ubiquitous water. It should NOT be a desert down here." ((3) on the card was "Keep as it is": the floors at 67, 99 and 331 a map.) So the alignment pick of "about 3 times" is refused: the floors stay teeming; the mix of bigger beasts against tiny ones is to be looked at with him. The Scald's floor, which holds none, is against his words.
7. The ship's research curve (alignment question 4), after the walk page's ship graphs: by card, Jan 1 ~8:50 AM PST, "The fast variant" (S doubled, cap 1.5: the ship gives a tenth by about day 26, half by about day 174, Deep at day 157 [simulated]). Binds THREAT_AND_PROGRESS and whoever builds the ship's research (needs C#).
8. Wagon load, after the wagon research (HanSolo `concepts/WholeGame/mass_and_strength/WAGONS.md`, 79a4d9278): by card, Jan 1 ~9:35 AM PST, "Real pull, big wagons". A beast pulls its real all-day figure (about 1 to 1.3 t a horse-sized beast on a road, less on sand); a large wagon holds about 4.5 to 9 t, so a full one needs 4 to 8 beasts. Needs C# on caravan mass and a re-run of the trade model.
9. Heavy goods under real masses, by card, Jan 1 ~9:35 AM PST, his words whole: "One correction: don't treat the Shuttle as realistic. It was set for game purposes by the makers. We need to change that too. It's always been FAR too small just to limit the player. This is a vehicle that can get to orbit: it should be able to carry far more than a cargo plane. Look up what cargo planes can carry to compare. (1) and yes, this raises the value of "cheap" but heavy goods: you're paying for transport and labor. But that also means a trader won't buy those stones for much at your settlement: they aren't worth much here. But if you carry them to a settlement, they absolutely are. Make sense? This defines what the price of goods are at different locations, based on how transportable they are." ((1) was "Keep it; raise prices".) So: real masses stay; a heavy good's price depends on where it is, by how hard it is to move there (cheap where it lies, dear where it was carried); the shuttle's hold (massCapacity 2000) is raised past a cargo plane's. A Monolith helper researches cargo plane payloads now.
10. The 180 things whose recipe and stated mass disagree, no class rule fits: his words whole: "This isn't a simple rule. Take the pyramid case. It should actually tart with how large the Pyramid is in-game, then work backwards to calculate how any blocks and what the total mass should be. So everything might change based on the intended size. And that's right. Designers I'm afraid are needed here." So each one is designed from its size in the game (cells and height) back to its blocks and mass; recipe and mass may both change. Designer work, one thing at a time; list at HanSolo `concepts/WholeGame/mass_and_strength/partB/tables/recipe_disagree.csv`.
11. The shuttle's hold, after the cargo research (HanSolo `concepts/WholeGame/mass_and_strength/CARGO.md`, b27683dea; def capture: passenger shuttle massCapacity 500, imperial shuttle 2000, both 5x3): by card, Jan 1 ~10:10 AM PST, his words whole: "(1) for atmospheric shuttles and almost nobody HAS a shuttle on this world, so it should feel VERY powerful. (4) for full orbital shuttles, even rarer, and yes it makes weight no longer an issue, only volume." ((1) was "About 20 t"; (4) "About 100 t".) So an atmospheric shuttle holds about 20 t; a full orbital shuttle about 100 t, where the limit is volume, not weight. Which of the game's craft is atmospheric and which orbital is for the designer.

## Monolith to the Conductor: the user's rulings of Jan 1 morning, and what needs routing, 2027-01-01 ~10:20 AM PST

The user asked for this report, in the Monolith session: "write a brief report based on our discussion and the work you've completed, as well as what remains being done, and send it to Archmagi's conductor to keep them in the loop. Especially tickets you've filed that need to get routed to builders properly."

**Questions left open for him: none.** Every open question of job 9 and of the alignment run got an answer this morning; his words are in answers 1 to 11 above.

**Ticket filed, needs a builder (please route):**
- `RIMMANDRAKE_FILL_THE_SCALD_FLOOR_WITH_ITS_OWN_BEASTS` (bug, DivingInteraction, needs a game; filed for BENCH, proposed, unclaimed, a31d49a171b). The Scald's sea floor spawns 0 animals on all 10 real maps while the Scald holds 5.5. His words: "Yes, the Scald has MANY creatures made for it, so there's something deeply wrong there the builder needs to fix." Leads and the acceptance test are in the ticket.

**Rulings that make work, no ticket yet (the Conductor routes each to its owner):**
- Strength and wagons (answer 8): a beast pulls its real all-day figure (about 1 to 1.3 t a horse-sized beast on a road); a large wagon holds 4.5 to 9 t, so a full one needs 4 to 8 beasts. C# on caravan mass. Research: HanSolo `mass_and_strength/WAGONS.md`.
- Mass is a creature's one true number, with its kind (droid, terrestrial, flier, sea creature, floater); everything else is calculated from the two (answer 3). Body size beats canon mass for the varactyl, rancor and kaadu (answer 2).
- Heavy goods (answer 9): real masses stay; a heavy good's price depends on where it is, by how hard it is to move there. New economy design, not a number change.
- Shuttle holds (answer 11): atmospheric about 20 t, full orbital about 100 t (limited by volume). Today: passenger shuttle 500 kg, imperial 2,000 kg. Research: HanSolo `mass_and_strength/CARGO.md`. Which craft is which is for the designer.
- The 180 things whose recipe and mass disagree (answer 10): designed one at a time from their size in the game back to blocks and mass. Designer work; list `mass_and_strength/partB/tables/recipe_disagree.csv`.
- ECONOMY (answer 5): the trader's purse caps a day's selling; salvage is raised to pay up to the cap. Unchecked: whether the ~40 a day cap is shared by every Jawa selling.
- Sea floors (answer 6): they stay teeming ("It should NOT be a desert down here"); the mix of bigger against tiny beasts is to be looked at with him. Truestore fact landed in `creatures.md` (0d357e03ed9).
- Ship research (answer 7): the fast variant (S doubled, cap 1.5). Needs C#; binds THREAT_AND_PROGRESS.

**Nothing of job 9 or the alignment run has loaded in a game.** The law's data file is on HanSolo branch `mass-and-strength` (85bf19756).

**Monolith now:** idle; no loop runs. This session checks this page at :13 and :43 for new work.
