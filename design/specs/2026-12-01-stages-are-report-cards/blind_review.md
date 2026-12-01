# Blind review: "stages are report cards", Design Version 0.1.0

The blind reviewer of `design.md`, `boundary.md`, `one_page.md`, `fork_measure.py` and `fork_readings.json` in this
folder. Opus 5.5, a detached BENCH run. One pass, 2026-12-01. Items: `RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_6A4E917148_BLIND`
(the blind review of `boundary.md`) and the blind review of the design that the Conductor ordered. This run did not open
`reviews.md`, `02-gpt.md`, `02a-gpt-blind.md`, `02-prompt.md`, `02a-prompt.md` or `01-three-ways.md`, or the ledger notes of
`RIMMANDRAKE_MAKE_STAGES_REPORT_CARDS_ONE_RUN_COMPLETES_NO_REBIRTH`. This run changed no file of the design.

Other files that were read to check claims: `measure/out_*.txt` and `measure/README.md`; `maturation_dispatch.py`
(the docstring of the tick, `stage_spend`, `ceiling_gate`, `void_units`, `holder_launch`, `holder_cap`);
`maturation_dispatch.json` (`stage_ceiling_tokens`); `modledger.json`; `design/RimMandrake/standing_rulings.md` §A
refusal carries its path to pass; the root `CLAUDE.md`; the file list and `test_table.json` of
`design/concepts/GimmeSomeSlack/version/`.

```
VERDICT: SOUND AFTER THESE CHANGES
```

The direction is right and the owner's words are read faithfully in most places. The fork measurement is honest and
its arithmetic holds. Nine findings must be merged before the build. Three of these findings come from text that the
design does not define (what the room holds, what evidence a live look gets, what "the same fault" means). Two of
these findings come from a standing owner ruling that §10 does not list. Each one has a small fix.

## SIGNIFICANT (most severe first)

- **§6 "The room": "the judged tree of the mod's own folders" either carries the earlier verdicts into the room, or
  makes a room that is not the judged commit.** | The concrete case, branch one: "the mod's own folders" includes
  `design/concepts/GimmeSomeSlack/` (the bars, the test table and the scene files are there). Then the room holds
  `version/polish.md`, whose lines today include "Fresh read of 8c13ce0390, 2026-11-24 ..." (an earlier verdict). The
  room also holds `version/blind_challenge/cycle_6_judge-...` (an earlier blind cycle), `version/passes/`,
  `version/scene_runs.jsonl`, `version/gaps_sorted.md`, and `version/evidence/fault_*.patch`. Each fault patch is named
  for the fault that the builder planted (`fault_switch_light_colours_swapped.patch`), so the patch names tell the judge
  what the builder tested. Look n+1 reads what look n and the builder wrote. The promise
  `the-room-holds-nothing-written-after-the-lock` is false, and §6 row "a shared file" is not closed. Branch two: the
  room excludes that folder. Then the judge has no test table. Also, each check that reads a shared file runs against
  the file as it was at the lock: the GSS test table names `src/RimMandrake/Utils` 40 times, and `FlowWorks`,
  `MandrakePatches` and `_Shared` 9 times [measured, a regex over `test_table.json`]. A builder change to
  `src/RimMandrake/Utils/<helper>.py` after the lock is absent from the room. The judge passes a tree that never
  existed (lock-time shared code with new mod code), and the verdict names commit B. That is an untrue pass. | The
  smallest change: define the room by an allowed list for each kind of look. The list holds the mod's source folder, the
  locked bars, the test table cut to the fields that a judge needs (test id, bar, command, the paths that the check
  reads), and every file at the judged commit that the scope's checks read (`rerun_relation.py` names them). Nothing
  else under `design/concepts/<Mod>/version/` goes into the room. Add a promise that the room holds no file outside
  that list, and test it with a planted `polish.md` line.

- **§5 "At the live game": the builder chooses and times the evidence, and nothing stops the builder from changing
  the game during the look.** | The concrete case: the builder captures the scene on build A, deploys build B, loads the
  game on B, and calls `judge_beside.py look GimmeSomeSlack look --sha B --evidence <the folder of A's captures>`. The
  program checks that the game has loaded B (yes) and that the tick did not move (yes). Then it copies A's pictures.
  The judge passes, and the verdict is sealed on B. In a second case, the folder holds four of five captures, and the
  fifth shows the label over the button. Again the judge passes. In a third case, the builder "goes on with other work"
  while the game is paused and calls a bridge tool that spawns, moves or removes a thing. The tick does not move, and
  the state that the judge reads is not the state that the program captured. The rule "the builder does not touch the
  staged scene" is an instruction only, and §6 does not list it. | The smallest change: (a) the program, not the
  builder, takes each capture that the scene contract or the walk station names, at the start of the look. Each capture
  carries the loaded build and the game tick. Evidence from the builder counts only when it carries the same stamps.
  (b) For the time of the look, the program holds the game's driver lock (`game_lock.py run <game> -- <look>`) and
  gives the lock back to the builder after the seal. Add both as promises.

- **§5 "The judge loop" and §12 choice 1 contradict the owner's ruling of 2026-11-12 (`standing_rulings.md` §A refusal
  carries its path to pass), and §10 does not list that ruling.** His words: "If they are found to be flawed, we need a
  process to immediately bring a neutral fixer in to repair them independent of the Judge itself so as not to bias
  towards pass = success". The rule also says: "Only a CALIBRATED brief's refusal has a consequence. ... An UNTESTED
  brief's refusal is stored and shown only." A refusal also needs `would_pass`, `smallest_fix` and
  `criterion_verdict` (`refusal_contract.py check`). | The concrete case: a fork refuses line item L. Its
  `criterion_verdict` says that the check reads the rect before the layout runs. Under §5 that judge becomes the fixer,
  rewrites the check that it refused on, and the next fork passes. The judge has repaired its own criterion, which he
  ruled out. A second case: the look at the live game is a new role file, so its brief is UNTESTED. Its refusal starts a
  fix under §5, but has no consequence under the standing rule. Two rules stand. A third case: the verdict shape of §5
  ("PASS, or REFUSE with each Problem as (line item, promise or bar, the concrete case)") lacks the three contract
  fields, so `refusal_contract.py check` refuses every refusal of the loop. | The smallest change: the refusing judge
  fixes a fault of the mod only. A refusal whose `criterion_verdict` is "flawed" goes to the neutral fixer
  (`roles/criteria_fixer.md`), and then a fork judges again. A role file of a look must be CALIBRATED before its
  refusal starts a fix (§6 already names the calibration through forks; make it a gate). The verdict shape takes the
  contract's fields. Add the 2026-11-12 ruling to §10.

- **§14 build order: tickets 1 and 2 without ticket 6 are not safe for Gimme Some Slack 0.3.0.** | Concrete case 1, the
  hold: ticket 2 keeps one builder run alive across cards. Today the tick reads `live` before `held`, and "a run that is
  already live finishes". So his hold (or a `pipe off`) placed at hour 2 lets the run go on to "ready for his walk",
  many hours later. The stop at the next turn is ticket 6. Concrete case 2, the void: `void_units` in
  `maturation_dispatch.py` takes "a run killed before it wrote a result" out of the ceiling whole. A builder run for a
  whole version that a WSL restart kills at hour 10, after it spent 40M weighted, gives all 40M back to the ceiling,
  and the next launch gets a holder cap of the full ceiling again (`holder_cap`: what is left of the ceiling). The void
  of the attempt only is ticket 6. Concrete case 3, progress: the tick's `stopped` reading ("the last run ended and the
  refused count did not fall") needs a run to end. One run that never ends is never read for progress. The reading at
  each reload and each hour is ticket 6. | The smallest change: move into ticket 2 the stop of a live run at its next
  turn on a hold or a `pipe off`, the void of the attempt in flight (or, as a stopgap, count a killed run's spend up to
  its last card mark), and the progress reading each hour. Alternatively, keep the tick's end of the run at each card
  boundary until ticket 6 lands. That is today's behaviour, and it is safe.

- **§5 "The judge loop", stop 2 ("the same fault comes back") has no rule that a program can apply. For a visual or
  in-game line item, stop 1 has no test to run. So a circle between two visual bars runs to the card's spend line,
  which is 250M weighted.** | The concrete case: bar A says "the overlay is readable at night" and bar B says "the
  overlay does not hide the terrain". Fix 1 darkens the backdrop, and a fork passes A. Fix 2 lightens it, and a fork
  passes B. Then a fork refuses A again: "the overlay text cannot be read on the night scene". Neither fix left a test
  that a program can run offline (each fix was shown on a scene, by a look), so stop 1 is blind. Two different judges
  word the case of A differently, so a string comparison does not see stop 2, and the design gives no other way to
  compare. The third refusal writes a line and the loop goes on, up to `stage_ceiling_tokens` = 250,000,000
  [measured, `maturation_dispatch.json`]. That is about ten times the whole spend of Gimme Some Slack 0.2.0 (23.3M
  [measured, `measure/out_coldread.txt`]). `boundary.md` lists the circle that no test shows under DOES NOT SURVIVE, but
  §5 says that this stop "sees the circle at its first return". | The smallest change: a refusal carries a structured
  key (line item, input or scene id, observed-result class) that the judge fills and the program compares. Add one
  stop that a program reads from the record of rounds alone: refusals that alternate between two line items whose fixes
  changed the same file (A, B, A) stop both line items with one NEEDS CONDUCTOR line.

- **§5 "Which cards owe a judge": the look at the live game is not limited to new or changed bars, and this
  contradicts his words of 10:47 PM 2026-11-30 ("only about things that actually changed ... Don't burn my tokens on
  things we already knew").** | The concrete case: Gimme Some Slack 0.3.0 has ten bars about what the player sees, and
  two of them are new. The look is owed when "the run holds a game with its scene staged, and a bar is about what the
  player sees", and "the first look of a scope reads all of it once". Nothing limits the scope to `round_scope`. So the
  first look of 0.3.0 judges eight bars that his walk of 0.2.0 passed and that nothing touched. The over-measure program
  of ticket 5 cannot flag it, because it reads "a line item that an earlier look passed", and no earlier look exists:
  the look at the live game is new. | The smallest change: a look of any kind is owed only for line items in
  `round_scope` or touched since their last pass, and his pass of the walk of the last version counts as an earlier
  look for the over-measure program.

- **§4 and §5: after a judge has read a check, the builder can repair that check, and no judge sees the repair.** |
  The concrete case: the in-game check of "the label does not overlap the button" fails. The builder made the mod, and
  it classes the check wrong ("the check reads the rect before layout"). It repairs the check and shows it FAIL on a
  planted gross overlap and PASS on the real build, where a slight overlap remains. The card completes by a program.
  The blind round read the old check, and a return opens no second round. The table of owed looks names "a run fixed
  code", and a repaired check is not named. Today a separate driver run made that classification. In this design the
  builder decides whether its own mod or its own check is wrong, so the builder judges its own work. | The smallest
  change: add "a repaired check" to the table of owed looks. A fork reads the repaired check and its two readings, and
  the card's exit does not count the row until that look passes.

- **§6 row "inside the blind round: two packets", which §6 marks "mechanical", does not hold: the room holds the code
  from the start.** | The concrete case: the blind judge of the tests-first lane gets packet one (the bars only), and
  its room already holds the judged tree. It opens `src/RimMandrake/GimmeSomeSlack/...` with its Read tool before it
  writes its tests. Its tests now follow the code, so the lane that §6 names as the answer to "forks share a blind
  spot" is lost. The promise `the-blind-round-gives-the-code-second` tests the order of the packets, so the promise
  stays green. | The smallest change: build the room of the first lane on the lock tree only. Add the snapshot commit
  after the judge's tests are committed, and test that the room of lane one holds no file of the judged tree.

- **§5 "A verdict is about one build" and §7: the read set of a visual look is not the read set of its check, so a pass
  on A can count on B after a change that alters the picture.** | The concrete case: a look passes the panel of bar X on
  commit A. On B the builder changes a shared GUI style def. The panel draws with that def, but the check of X does not
  read it. `rerun_relation.py` names the read set of X's check and finds no touch, so the look on A counts on B, and
  the panel on B is never seen by a judge. The rule "when the relation cannot be read, it runs again" does not apply,
  because a relation was read, and it was the wrong one. | The smallest change: a look at a live game or at a picture
  counts on the loaded build that it saw, and on a later build only when no deployed file of the mod and no mod of its
  list changed (the build match). Its read set is the deployed mod, not its check.

## CHOICES TAKEN FOR THE OWNER

1. The refusing judge makes the fix: **supported for a fault of the mod** (his words of 12:19 AM). **Not supported for a
   fault of the criterion**: his ruling of 2026-11-12 asks for a neutral fixer that is independent of the judge (third
   significant finding).
2. The loop has no count of rounds: **supported** ("This can continue quite quickly until it's gotten right"). The
   measured refusal rate and the sign at three follow his 2026-11-13 number. But stop 2, on which this choice rests,
   is not yet mechanical (fifth significant finding).
3. The loop to a pass applies to mods, and "no third read" stays for pipeline code: **supported** (his words name "a
   mod"; this is the narrower reading).
4. The reload at 400,000: **supported** (his card; the model puts the cheapest point at 340k, and 400k costs about 2.6%
   more by the same model; see FIGURES).
5. On his hold, a live run stops at its next turn: **supported** (a hold that lets a run for a whole version finish has
   no effect; the build order must deliver it with ticket 2, not ticket 6).
6. Every look of a blind round is a fork, the first included: **supported** (the measured cost is 37k for the first look,
   paid back after 1.24 looks; a fork of a preparation that saw no work is as blind as a cold start).
7. A program completes a card: **supported** (his "report cards you can complete", and the standing rule that a
   program's check decides).
8. One writer of a file at a time: **supported** (safety, no cost to him).
9. A game is held only while the next act needs it, and a look takes no slot: **supported** (the four-slot deadlock is a
   concrete case). See POLISH for the slot's own danger and the clone pool.

## RULES

Changed rules that §10 does not list:

- `standing_rulings.md` §A refusal carries its path to pass (owner, 2026-11-12): the neutral fixer for a criterion, the
  rule that "only a CALIBRATED brief's refusal has a consequence", the three contract fields, and "the third refusal of
  one clause triggers repair". The judge loop changes all four (third significant finding).
- Root `CLAUDE.md` §Code is clean: "A run that fixes code files the fresh reader of its fix as a ticket ... the ticket
  lane launches the reader." In this design the builder calls `judge_beside.py` for the fresh read at once. If both
  rules stand, one fix gets a fork read and also a cold reader from the ticket lane (about 208k weighted more for each
  fix, by the measured cold case). `fast_add.py status` closes a fast add only when "the fresh reader ticket is filed".
  If fresh reads move to `judge_beside.py`, that close condition must change, or a fast add never closes.
- Root `CLAUDE.md` §A stage is a report card lists four real stops. `design.md` §8 adds a fifth, the card's spend
  line, and `design.md` §2 line 8 lists four. A builder that reads the closed list in `CLAUDE.md` does not stop at the
  spend line.

Texts that would keep the old rule after the build:

- No ticket of §14 rewrites a rule text. §10 lists the rows, but the six tickets are code only. After the build these
  texts still say the old rule: root `CLAUDE.md` §Each mod version gets one blind round ("One fresh reader validates
  each mod repair"); §Touching code has a cost ("moves the mod back a stage. The run files that line itself"); the
  Maturation Pipeline spec §5 (one run per stage; "the program never advances", also in the docstring of the tick in
  `maturation_dispatch.py`: "ready ... the program never advances"); `standing_rulings.md` §Owner hold ("A run that is
  already live finishes"); `sleep-and-resume/findings.md` rule 1. Add a seventh ticket, or a line in each ticket, that
  rewrites each text in the same publish as its code.
- Root `CLAUDE.md` §A stage is a report card says "The loop repeats until a judge passes the work", with no exception
  for pipeline code. §Code is clean says "There is no third read." Choice 3 resolves this conflict in the design, but
  both texts stand today and after the build.
- Root `CLAUDE.md` §A fresh judge may judge beside the live game says "One inspection, then one check of each repair.
  Never a third look at the same picture." That text can be read as a count of rounds, against choice 2. Reword it as
  "never a second look at the same picture on the same build".

## FIGURES

- §9 before column, every cell for the three versions: runs; boundary runs with their hours and tokens; work, driver
  and judge runs; tokens of all runs; span; hours live; tick time in launched, settling and launch wait; his hold and his
  walk; the gaps; tokens spent before the first new act: **holds** (each sum recomputed from `measure/out_measure.txt`,
  `out_measure2.txt`, `out_ticks.txt` and `out_coldread.txt`). The 13 cold loads (1.5 to 12.1 min) and the count of
  384 fresh reads with 62 to 96 flags were not checked: no output in `measure/` holds them.
- "a run was live 20.8 h" (ticks) against a run wall sum of 17.1 h (`out_measure.txt`): **holds** as labelled (the
  ticks state). The two readings differ by 22%, and the row does not say which reading it is.
- Pyrelands' split between work runs and judge runs: **differs** between the scripts (`measure2`: judge 3.9M, work
  6.0M; `coldread`: judge 7.1M, work 2.0M). The total holds. The design cites only `measure2`.
- §5 fork table: **holds**. With weights of 1 for input, 2 for a 1 h cache write, 0.05 for a cache read and 5 for
  output, `usage` gives 174,433, 70,377, 65,142 and 208,003 exactly. The break-even of 1.24 looks holds; "25% less" holds
  (25.5%); "37k more" holds for fork A (32k for fork B).
- §4 reload model: **holds** for the cheapest point (my recomputation gives 340k). "300,000 and 400,000 cost within 2%"
  **differs** a little: 300k costs 1.8% more and 400k costs 2.6% more on the whole modelled cost (2.4% and 3.4% on the
  part that the ceiling moves). The conclusion stands.
- Refusal arithmetic (1.19 to 1.33 validations; 3% to 6% reach a third round; about 1% reach a fourth): **holds**.
- §9 after, "4.8 h of measured cost goes (13%)": **holds** (2.7 + 2.1 = 4.8 h of 36.6 h). "The 4.8 h is inside the
  13 h" **differs**: only 1.5 h of the boundary runs (32 + 9 + 28 + 21 min) are in the four measured gaps. The preflight
  steward (21 min), the route at 06:51 (31 min) and the pre-human steward (18 min) are at moves that the 13 h does not
  measure. Up to 1.2 h is beside the 13 h, not inside it.
- §9 after, "tokens of the version about 15M to 17M, about 30% (guess, ~50%)": the arithmetic of the saving holds
  (4.0M of boundary runs plus 3M to 4M of first acts; no saving counted twice). **Costs left out:** (1) the walk-brief
  reader stays, but today's pre-human steward, a boundary run that did that work, is counted as saved; (2) the looks at
  the live game are new and have no counterpart today, and each one carries pictures; (3) the preparation is paid again
  when two looks of one kind are more than an hour apart (the GSS 0.2.0 in-game visits started at 13:13, 22:35 and 04:24,
  so the cache dies between visits); (4) one room per look. My reading: about 16M to 19M, a saving of 20% to 30%
  [guess ~50%]. The stated confidence is fair, but the range should go down to 20%. No figure is wrong by more than a
  quarter.
- "the validation of one repair: 208k cold against 65k to 70k by a fork": **holds** for the measured case (a small code
  fix, 15 promises) and only while the preparation is in the cache. A look at a mod reads more work, so the fork's own
  part grows and the saving per look stays about the preparation (about 160k).

## PROMISES

- `the-same-fault-again-stops-its-line-item`: **not testable as written**. No rule says when two concrete cases from two
  judges are "the same". A test can plant two identical strings and go green while the real stop never fires (fifth
  significant finding).
- `the-blind-round-gives-the-code-second`: testable as written, but **green on the real defect**: it tests the order of
  the packets while the room holds the code (eighth significant finding). Reword it to say what the room of lane one
  holds.
- `the-room-holds-nothing-written-after-the-lock`: **not testable until "the mod's own folders" is defined** (first
  significant finding).
- `a-void-run's-spend-follows-his-card`: "as today" is not a testable statement for a run that spans the version. Today
  the whole run killed before a result is voided. Write which tokens an attempt holds (from the card marks and the
  attempt's start).
- `the-ceiling-is-read-on-the-card`: "stops the card" names no act that reaches a live run. Today the ceiling gates
  launches only (`ceiling_gate`), and a run for a whole version has no next launch. Say how the run is told (the same
  channel as the hold's stop at the next turn), and test that the run gets that order.
- Behaviours in the design with no promise: the program captures the evidence and stamps it with build and tick, and
  holds the game lock during a look (second significant finding); the scope of a look holds every owed line item (an
  under-scoped look must not complete a card); a look is owed for a repaired check (seventh significant finding); the
  wake at least once in 50 minutes; the release of the game when the run turns to offline work; the clean environment
  of the judge's unit; no session-search tool for a judge; the fixer publishes from a real clone, not from the room.
- Every promise on the page has its `(PLANNED: <ticket>)` mark, and each named ticket is in §14.

## NO CASE FOUND

- Point 3, a loop that spends with no progress and that none of the four stops sees: no case found. The card's spend
  line sees every loop. The significant fact is how late it sees one (fifth significant finding).
- Point 1, a path by which the builder's words reach the judge through the packet or the fork: no case found. The
  allowed fields, the copy of the evidence, the sha check of the prepared transcript and the rule that a session that
  got a packet is never forked close these paths. The paths that remain are through the room, the evidence and the game
  (first, second and eighth significant findings).

## POLISH (one line each; no ticket)

- `design.md` §2 line 8 lists four real stops; the §8 table lists five (the spend line). Make them agree.
- Card marks are written by the run itself: a builder that marks a complete card while it works on in-game repairs moves
  the spend off the card line (the run's holder cap still bounds it).
- Stop 1 can end real work: an earlier fix's test that asserts the text "No target" goes red when a later fix correctly
  changes the text to "No target in range", and both line items stop. Let the fixer class the red test (a check that is
  wrong, or a real circle) before the stop fires.
- One room for each look draws a clone from the pool of 16 and from the disk floor; the design does not count rooms.
- A look that the tick starts because the run died has no run slot to ride on; say what slot it takes.
- "A look takes no run slot" removes the slot's own guard (machine load and spend rate) for looks and fixers; name the
  danger that the slot guards and why looks do not bring it back.
- Nothing keeps a prepared session warm between visits; a cheap fork that only reads the preparation, once in 50
  minutes while a version is live, would keep the saving (§15 already names the measure).
- A Claude session resumes only from its own project folder, so a judge that becomes the fixer must continue in its
  room. Say how the room becomes a clone that can publish.
- "The model of each role" does not change, but a fix by an Opus judge replaces a fix by a Sonnet fixer; say so in §10.
- The fixer's test is named for the refused case, so look n+1 learns what look n found. Today's fresh reader accepts
  this, but the §6 row "the builder or the earlier fixer writes to the judge" says "mechanical". Mark that row
  "instruction", and extend the rule "no reasoning about the review in the work" to the fixer.
- `a-look-request` lets the builder choose the scope; the over-measure program flags a scope that is too large, and
  nothing flags a scope that is too small.
- §9 "a run was live": say that the reading is the ticks state, not the run wall sum.
