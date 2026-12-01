# What the reviewers said, and what was done with each point

Two reviews, in this order: GPT (blind, then a critique), and then a blind Opus run that read the design cold. The
section "The blind review (Opus)" is the second one. Section numbers in the GPT tables are those of the design before
the blind review; where the merge of the blind review changed a part again, its section says so.

The reviewer is GPT, reached through `python3 src/RimMandrake/Utils/gpt_consult.py` (the one Codex door), with no
tools (`--lockdown`). Two consults, in this order, on 2026-12-01:

1. **Blind.** It got the problem only (`02a-prompt.md`), and no design of ours. Its answer: `02a-gpt-blind.md`.
2. **Critique.** It then got the three ways and the design, with the author not named (`02-prompt.md`). Its answer:
   `02-gpt.md`. The copy that it got was the design before this merge.

The rule of this page: a point is **taken** when it names a concrete case (this input or this sequence of events, and
this wrong result). A point with no concrete case is recorded as **not taken**, with the reason. Each taken point
names where the design changed. The judgement of each point is this run's, not the reviewer's.

One fault of the blind step: the copy of the design that the critique got still held his order in his words ("spend
some fable time"). So the reviewer could read which model the owner had ordered. The author was not named.

## The blind answer (before it saw any design)

| point | verdict | what was done |
|---|---|---|
| Its pick: one builder session across the cards, judges behind a boundary that a program controls, programs that record completion. The same shape as Way 2 | agrees | nothing to change; recorded as an independent answer that reached the same shape |
| A program, not the builder, controls what a judge is given; "the builder cannot supply a review conversation" | taken (case: a builder that writes the judge's prompt can argue its work in it) | `design.md` §5 "How a judge is started": the packet is built from allowed fields; the builder gives pointers only |
| The game is held by a resident process, not by one session; builder and judge take turns at it | taken | §4: the unit holds the game lock across a reload; §5: the builder does not touch the scene during a look |
| Its second design: a graph of obligations and evidence, with a scheduler | taken as Way 4, not picked | `01-three-ways.md` Way 4. Its small form is taken: a verdict and a completion each name the build that they read (§5, §8) |
| The loop: no count of refusals. "The nine-refusal incident ... does not establish that nine, five, or three refusals is the right limit." Stop on shown lack of progress and on a spend line | taken | §5 "How the loop ends" has no count of rounds |
| A killed run spends no trial, but its real spend should still count, "otherwise repeated kills could bypass the protection" | **not taken** for a system kill: his card of 2026-11-18 takes a void run off the ceiling, and the repeated launch after a kill has its own stop (`REPAIR_LAUNCH_MOST`, `system_fault_stop`). **Taken** for a look that is taken again for a fault of ours (see the critique, point g) | §8 |
| Ways into a fork that our first table lacked: the wrong session forked; memory, session search and MCP tools; environment and temp files; the live game showing it; an earlier certificate; a judge that goes on calling itself fresh after it talked | taken, each as a row | §6 table |
| Inside the blind round, the judge commits its own tests before it gets the code | taken (it is today's "tests first"; now a promise with two packets) | §6 table; `boundary.md` `the-blind-round-gives-the-code-second` |
| Every verdict needs the exact identity of the source, the build and the scene | taken | §5 "A verdict is about one build" |
| Forks share one preparation, so they share blind spots; fresh is not diverse | taken as a stated limit | §6 "What freshness does not give" |
| The timing evidence shows no latency gain from a fork | agrees with the reading | §5: "Seconds: no saving on this case" |
| Measure first: cost and time for each accepted change; whether the delta selection misses a check; the progress of the repair loop | taken as the list of what is not known | §15 |

## The critique (after it saw the design)

### The four ways

| point | verdict | what was done |
|---|---|---|
| Way 1: the game load is a matter of who holds the lock, not of stage runs; a unit that holds the game makes Way 1 a fallback. A launch at a run's end needs an event, not the 60 s tick | taken (case: a run that ends 1 s after a tick waits 59 s) | `01-three-ways.md` Way 1, corrected |
| Way 2: a capacity deadlock. All slots hold builders that each wait for a judge; judges use the same slots; none starts | taken (`max_live` is 4 today) | §4: a look rides on its run's slot |
| Way 2: a judge that fixes while the builder goes on needs an integration rule | taken (see h) | §5 "One writer of a file at a time" |
| Way 3: smaller contexts are not less spend; passes on different builds do not add up | taken | `01-three-ways.md` Way 3 |
| Way 4: its cost is not all or nothing; the graph alone keeps no game loaded | taken | `01-three-ways.md` Way 4; its first part is in the design |

### The picked design

| point | the concrete case | verdict | what was done |
|---|---|---|---|
| a. A loop with no progress that no stop sees | Bar A wants alphabetical order; bar B wants the order of entry, with the input `["Z", "A"]`. Each fix passes its own validation; the two loops undo each other | **taken; the stop was wrong** | §5: new stop 1, "a fix breaks an earlier fix". Each fix keeps its red-then-green test; a later fix that turns one red stops both line items |
| a. A stop that fires on a loop that works | One knockback bar: a crash on an empty target, then a throw through a wall, then a fault after a save and load. Three real faults on one bar | **taken; the stop was wrong** | §5: the stop "the same promise fails twice in a row" is removed. The stops now read the concrete case (the same input and the same wrong result again), not the bar |
| a. The history of the third-refusal sign is not defined | If it starts again at a PASS, the circle escapes it | taken | §5: the count is for one line item in one version and does not start again at a PASS; it is a sign, not a stop |
| b. A marker scan misses a finding with no path in it | A preparation result says "the floating label flickers while paused" | taken | §6: the prepared session gets only a Read tool on its reading list; the check reads every call. Measured in this run: the prepared session ran one `grep` against its instruction, and the new check is red on it |
| b. An allowed pointer leads elsewhere | A link in the capture folder to the builder's progress notes | taken | §5: real paths, links refused, evidence copied into the room |
| b. A script opens a fenced file; the transcript does not show it | A judge runs an allowed script that reads the ledger and prints the diagnosis | taken | §6 "The room": the room does not hold those files; the transcript check is a second detector only |
| b. Source comments carry reasoning | "We ruled out event ordering; do not investigate it." | taken as a stated limit, not closed | §6 last row, marked instruction; `boundary.md` DOES NOT SURVIVE |
| b. The first blind look cannot become the prepared session | A cold session prepares, reads the code, gives a verdict; its transcript is now used up; a fork of it holds the code | **taken; the design was wrong** | §5: the preparation is its own session, made before any work is given; every look is a fork of it. Checked: the CLI has no flag to resume at an earlier message |
| b. The room was ticket 7, the pilot was tickets 1 and 2 | A fork with ordinary access reads `PROGRESS:` before the room exists | taken | §14: the room is part of ticket 1 |
| c. A record that is stale, not lost | `cause.refuted` says "the callback is registered once", found on build A; build B registers it twice; the new segment trusts the record | taken | §4: a cause record names its build and is marked when its files changed |
| c. A checkpoint that lags the game | The staged inventory was used up after the checkpoint; the new segment reads a disabled button as a UI fault | taken | §4: the first act of a new segment is to reconcile with the clone and the live game |
| c. No headroom at the ceiling | The context crosses 400k in an experiment and the next tool output overflows the window | **not taken**: the window of the model in use is 1,000,000 tokens (measured, `contextWindow` in the fork results) and the largest context of the three versions was 805,000 with no death. The run also writes its state after each step, so a death loses one step | none |
| d. The look is about another state | A pawn is inside the effect at the capture and outside it at the judge's state read | taken | §5: the game is paused for a look, and a look whose tick moved is void |
| d. The look is about another build | Build B is on the disk; the game still has build A loaded; the PASS is recorded for B | taken (a real property of this game: a deployed DLL is not loaded until the game loads again) | §5: the program reads which build the game has loaded and refuses the look otherwise; how the bridge reads it is in §15 |
| e. A card reads complete and the mod is not | The tick reads green rows for build A; the builder publishes B; the tick writes "complete" | taken | §8: a completion names its commit, and "complete" is read against the mod as it is now, by the delta rule |
| f. The art row excluded too much | A 16-pixel icon becomes 64 pixels and covers the next button | taken | §7: each check that reads a changed file runs again; only the whole bar is not validated again |
| f. A change outside the mod | Another mod changes the order of a Harmony patch | already covered: each row records its mod list and game build, and the build match refuses a row of another list | §7: one row added that says so |
| g. Spend that no line sees | The builder spends 20k; its judges and fixers spend 2M with no card mark | taken | §8 "Every launch has a card that pays for it" |
| g. Spend before a segment's first mark | Many reloads, each with a start that no card owns | taken | §8: it counts on the card of the last mark |
| g. A void that is retried with no end | A judge reads a fenced file each time; each look is void and spends no trial | taken for a fault of ours (not for a system kill) | §8: such a look counts its tokens and stops at the second in a row |
| g. Ceilings are checked only when a child ends | no case given beyond the above | not taken as a change: each run has its own watchdog from outside (`spend_watchdog.wrap`), and the tick reads the card each 60 s | none |
| h. Two writers | The fixer and the builder both change one cooldown field; or a changed event and a changed handler pass alone and fire twice together | taken | §5: the fix lands by `./publish`; the builder does not publish the held files; the next look judges the published commit; the delta counts from the last judged commit |

### The claims

| point | verdict | what was done |
|---|---|---|
| Claim 1 claims more than the count shows (FlowWorks has 10 runs across stages) | taken | restated in `01-three-ways.md` and in §9 |
| 17% uses the transcript total; by the run records it is 15.7% | taken | both figures are given with their totals |
| Ten passing checks are not ten proofs of blindness | taken | claim 3 says what the check shows and what it does not |
| The fork's two-look saving is 25%, not two thirds; the break-even is 1.24 looks; one repair needs 1.19 to 1.33 validations, so the preparation must serve many fixes | taken | §5 "The fork: what was measured" |
| The reload model: the stated parts give 205k, not 300k to 400k | checked: the 205k is the growth of one segment; with the measured 135k that a segment starts with, the cheapest ceiling is 340k, and 300k and 400k cost within 2% of it. The starting context was missing from the text | §4 and claim 6 now state it; "not proven best" is said |
| The upper bound of the 16% to 25% assumes 34 more fixes; an unflagged fix is not a right fix | taken | §5 and claim 7 |
| The third and fourth round rates: 2.6% to 6.3% and 0.4% to 1.6% | agrees with the design's rough figures | §5 now gives the ranges |
| Claim 9: a packet with no builder text is not yet a blind judge | taken | the room, §6 |

### The table of before and after

| point | verdict | what was done |
|---|---|---|
| "Runs that end for a stage: 16" reuses the count of runs | taken | the row now reads "runs of the version" |
| The 4.8 h is a measured cost; that all of it goes is a claim | taken | the last column says so |
| The 13 h must not be added to the 4.8 h | agrees; the table did not add them | the row now says that the 4.8 h is inside the 13 h |
| 2.07M / 400k is six segments, not eight | checked: a segment grows from 135k to 400k, so 2.07M / 265k is 7.8 | the row now names the 135k |
| A faster mod can make other mods wait (a game or a slot kept while waiting) | taken | §4 (the two rules) and §9 (UNMEASURED for several mods) |
| "One cold load for each stay" holds only while the right build is loaded | agrees; the design says it | none |

### Other

| point | verdict | what was done |
|---|---|---|
| It could not name an option from its blind answer (that answer was not in the second consult) | a fact of the method: the two consults share no memory | none |
| A persistent supervisor that owns the game and the clone | already the design (the unit) | none |
| Test the hostile cases before the savings: a late verdict, a changed loaded assembly, a cut publish, a link, two patches that pass alone | taken | §14 "The first tests are the hostile cases"; each is a promise on `boundary.md` |
| Its first change: every look names an exact build and scene; one writer publishes; a verdict or a completion counts only while its inputs stand. Required, with the room, before the pilot | taken | §5, §8, §14 (ticket 1 holds the room; ticket 2 holds the completion with its commit) |
| Its pick after the critique: Way 2, with the small part of Way 4 | agrees with the pick | none |

## The blind review (Opus), merged once on 2026-12-01

The reviewer is a fresh Opus 5.5 run that did not write the design. It read by `review_brief.md` and did not open
this page, the GPT files or `01-three-ways.md`. Its file is `blind_review.md` (landed 3d084713172d). Its verdict:
SOUND AFTER THESE CHANGES. The author of the design merged it in one pass. The rule of this page holds: each finding
has a concrete case, and each one changed the design. No finding was answered with a reason only. Section numbers
are those of `design.md` after the merge.

### The nine significant findings

| the finding | its concrete case | what was done |
|---|---|---|
| The room ("the judged tree of the mod's own folders") either carries earlier verdicts or is not the judged commit | With the mod's design folder in the room, the judge reads `version/polish.md` ("Fresh read of 8c13ce0390 ..."), an earlier blind cycle and the names of the planted fault patches. Without it, a helper in `src/RimMandrake/Utils` that changed after the lock is absent, and the judge passes a tree that never existed | §6: the room is a plain folder with an allowed list for each kind of look, copied from the judged commit: the mod's source, the locked bars, the test table cut to the judge's fields, every file that a check of the scope reads, the evidence. Nothing else of the mod's version folder. Promises `the-room-holds-only-its-allowed-list` (planted `polish.md` line), `the-room-holds-the-shared-files-of-the-judged-commit`, `the-room-has-no-history` |
| At the live game the builder chooses and times the evidence, and can change the game during the look | Pictures of build A handed in for build B; four of five captures; a bridge call that moves a thing while the game is paused | §5 "At the live game": the program takes each capture that the scene's contract names, stamped with the loaded build and the game tick; a builder's capture counts only with the same stamps; the look holds the game's driver lock; a scene fingerprint is read at the start and the end. Promises `the-program-takes-the-evidence-of-a-live-look`, `the-look-holds-the-game's-lock`, `a-look-whose-tick-or-scene-moved-is-taken-again`. The request to the program no longer names an evidence folder |
| The judge loop went against his ruling of 2026-11-12, and §10 did not list it | A judge whose `criterion_verdict` says the check is wrong becomes the fixer and rewrites the check that it refused on; the look at the live game is an UNTESTED brief whose refusal starts a fix; the verdict lacks the contract's three fields | §5: the judge fixes a fault of the mod only; a flawed or unattainable criterion goes to the neutral fixer; a look's brief is calibrated before its refusal starts a fix; the verdict is a record of `refusal_contract.py` with a key; the standing counts of 2026-11-12 are kept. §10 lists the ruling as kept. §12 and `one_page.md` put the question to him, with his ruling of 2026-11-20 beside it. Promises `a-flawed-criterion-goes-to-the-neutral-fixer`, `a-refusal-is-a-record-of-the-refusal-contract`, `an-untested-brief's-refusal-starts-no-fix`, `the-third-refusal-of-a-bar-brings-the-neutral-fixer-and-the-alarm` |
| The build order (tickets 1 and 2 without 6) was not safe for Gimme Some Slack 0.3.0 | His hold at hour 2 lets a run for a whole version finish; a run killed at hour 10 after 40M gets the whole ceiling back; a run that never ends is never read for progress | §14: the ticket that keeps a run alive across cards is first and carries the stop order (hold, `pipe off`, spend line), the void of the attempt in flight only, and the progress reading. §8 says how each works. Five tickets were filed again under new names with the new scope; the sixth got its order. Promises `a-hold-reaches-a-live-run`, `a-run-that-does-not-take-the-order-is-cut`, `a-kill-gives-back-only-the-attempt-in-flight`, `a-live-run-is-read-each-hour-and-not-ended`, `a-segment-is-judged-as-a-run-is-today`. One change against the reviewer's wording: the hourly reading raises a line and ends no run, because 10 of 1,373 measured gaps between recorded acts of working runs are longer than 60 minutes (`measure/act_gaps.py`) |
| Stop 2 ("the same fault comes back") had no rule that a program can apply; for a visual line item stop 1 has no test; a circle between two visual bars runs to 250M | "Readable at night" against "does not hide the terrain": one fix darkens the backdrop, the next lightens it | §5 "How the loop ends": a refusal carries a key (line item, input or scene id, class of the observed result) and the program compares keys; a new stop reads the record of rounds alone (A, B, A with a file in common). The sentence "sees the circle at its first return" is gone; the text says that the spend line sees every loop but late. Promises `the-same-key-again-stops-its-line-item`, `two-line-items-that-take-turns-stop-both`. `boundary.md` DOES NOT SURVIVE names what is still unseen (a key filled differently; a circle with no test and no common file) |
| The look at the live game was not limited to new or changed bars, against his words of 10:47 PM | Ten bars about what the player sees, two new: the first look of 0.3.0 judges the eight that his walk of 0.2.0 passed | §5 "A look is owed only for the delta" and "The program computes the scope"; §7; his walk's pass counts as the earlier pass for the over-measure program. Promises `a-look-is-owed-only-for-the-delta`, `the-program-computes-the-scope`, `his-walk-pass-counts-as-the-earlier-pass`. The question goes to him on `one_page.md` |
| The builder can repair a check that a judge has read, and no judge sees the repair | The check of "the label does not overlap the button" fails; the builder calls the check wrong, repairs it to pass with a slight overlap left; the card completes | §4 and §5: a check or a scene that the builder repaired owes a look by a fork, and its row does not count before that look passes. §10 lists it as a narrowing of the 2026-11-20 rule. Promise `a-repaired-check-owes-a-look` |
| The "two packets" of the blind round did not hold: the room had the code from the start | The first-lane judge opens the mod's source with its Read tool before it writes its tests | §6: the room of the first lane holds the bars, the logic kernels and the settings only; the rest is copied in after the judge's tests are committed. Promise `the-room-of-lane-one-holds-no-file-outside-its-list` replaces `the-blind-round-gives-the-code-second` |
| The read set of a visual look is not the read set of its check | A look passes a panel on A; on B a shared GUI style def changes; the check does not read it, so the pass counts on B | §5 "A verdict is about one build": a look at a picture or a live game counts on the build that it saw, and on a later build only when no deployed file of the mod changed. This holds for the line items that owe a look; a bar that owes no look is his question 2. Promise `a-picture-look-counts-on-the-build-that-it-saw` |

### Its reading of the nine choices

All nine read as supported, the first one for a fault of the mod only. Choice 1 is now split (the mod: the judge; the
criterion: the neutral fixer). Choice 5 (the hold) is built with the first ticket. Four choices were added by the
merge (§12, 10 to 13), and three questions are his (§12; `one_page.md`).

### Rules

| point | what was done |
|---|---|
| The 2026-11-12 ruling is changed and §10 does not list it | listed in §10 as kept; the design now follows it |
| The fresh-reader ticket would be a second read of each fix; `fast_add.py status` would never close | §5 "No second read of the same fix"; §10 row; ticket 2 carries the change of `fresh_reader.py`, of `fast_add.py status` and of the two rule texts. Promise `a-fix-that-a-look-has-read-gets-no-fresh-reader-ticket` |
| Root `CLAUDE.md` lists four real stops; the design has five | corrected now in `CLAUDE.md` (the spend stop of the run, or the stage ceiling) and in §2 line 8 |
| No ticket rewrites a rule text | each ticket of §14 names the texts that it rewrites in the same publish as its code, and the selftests that pin old words |
| Root `CLAUDE.md` says "The loop repeats until a judge passes" with no exception for pipeline code | corrected now: "For a mod, the loop repeats ..."; "For pipeline code, the rule of §Code is clean stays" |
| "Never a third look at the same picture" can be read as a count of rounds | **not changed now, with the reason:** the words are pinned by two selftests of the step that landed tonight (`selftest_fresh_judge_beside_game.py`, `selftest_touching_code_cost_rule.py`) and stand in a role file and an agent file. Today they are true of what is built: one check of each repair. Ticket 3, which builds the loop, rewrites them with their tests (§14). §10 has the row |

### Figures

| point | what was done |
|---|---|
| The 13 cold loads and the 384 fresh reads have no output in `measure/` | measured again with scripts in `measure/`: `cold_loads.py` (13 records, 1.5 to 12.1 min, median 3.7: holds; the record is the stop, deploy and start of the game, not the load to a map) and `fresh_reads.py` (395 closed, 62 to 98 flagged, 16% to 25%: holds) |
| "A run was live 20.8 h" does not say that it is the tick's state | the row says so, with the wall sums beside it |
| Pyrelands' split between work and judge runs differs between two scripts | §9 says which script the design uses for what, and why `coldread.py` differs (a resumed session) |
| "300,000 and 400,000 cost within 2%" | corrected: 1.8% and 2.6% more |
| "The 4.8 h is inside the 13 h" | corrected: 1.5 h of the boundary runs is inside the four measured gaps, 1.2 h is beside them |
| The token saving: 20% to 30%, with four costs left out | taken: §9 and `one_page.md` say 20% to 30%, and name the costs (the walk-brief reader stays; the looks at the game are new; the preparation is paid again after an hour; a room for each look; and the look at a repaired check, which the merge added) |
| "37k more" holds for fork A, 32k for fork B | corrected: 32k to 37k |
| The fork's saving holds for a small case and while the cache lives | said in §5 and in the §9 row; the saving of a look is about the preparation |

### Promises

| point | what was done |
|---|---|
| `the-same-fault-again-stops-its-line-item` is not testable | replaced by `the-same-key-again-stops-its-line-item` (same key and different words stop; same words and different keys do not) |
| `the-blind-round-gives-the-code-second` is green on the real defect | replaced by `the-room-of-lane-one-holds-no-file-outside-its-list` |
| `the-room-holds-nothing-written-after-the-lock` is not testable | replaced by three promises on the allowed list |
| `a-void-run's-spend-follows-his-card` ("as today") | replaced by `a-kill-gives-back-only-the-attempt-in-flight`, which says which tokens |
| `the-ceiling-is-read-on-the-card` names no act that reaches a live run | the stop order (§8); the promise now says that the run gets the order |
| Behaviours with no promise | each has one now: the evidence and the lock of a live look; the scope (`the-program-computes-the-scope`, `a-card-reads-a-look-for-each-owed-line-item`); the repaired check; the wake (`a-waiting-run-wakes-within-fifty-minutes`); the release of the game (`a-card-mark-with-no-game-work-releases-the-game`); the clean environment and no session search (`the-judge's-unit-gets-a-clean-environment`); the fixer's clone (`the-fixer-publishes-from-a-clone-not-from-the-room`) |

`boundary.md` now holds 78 promises (52 before). Each one runs offline against planted facts, a fake clock, a fake
judge, a fake game lock or a folder that stands in for a room.

### Polish lines

The reviewer's twelve polish lines are all in files that this merge changed, so each one was done:

| line | what was done |
|---|---|
| four stops against five | §2 line 8 and `CLAUDE.md` |
| the run writes its own card marks | §8 "A mark is checked against the acts"; promise `a-mark-is-checked-against-the-acts` |
| stop 1 can end real work (a test that pins a text) | §5 stop 1: the fixer classes the red test first; promise `a-test-classed-wrong-stops-nothing-and-owes-a-look` |
| rooms are not counted against the clone pool | §6: a room is a plain folder, not a clone; only a fixer takes a clone |
| a look that the tick starts has no slot to ride on | §4; promise `a-look-with-no-live-run-takes-the-mod's-slot` |
| what the slot guards | §4: the machine's load; a look starts only under the load line |
| nothing keeps a prepared session warm | §5: a keep-warm, planned, built only after the measure of §15 |
| a session resumes only from its own folder | §5 and §6: the fixer goes on in its session with a clone as a second working folder; §15 names it as not run |
| an Opus judge's fix replaces a Sonnet fixer's | §10 row |
| the fixer's test name tells look n+1 what look n found | §6 row, marked instruction; `boundary.md` DOES NOT SURVIVE |
| nothing flags a scope that is too small | §5 and §7: the program computes the scope, and a card reads a look for each owed line item |
| "a run was live" | §9 row |

### No case found

The reviewer found no case for a loop that no stop sees (the spend line sees every loop, late), and no path for the
builder's words through the packet or the fork. Nothing to change.

## Where the reviewers and this run disagree

- **Headroom at the ceiling** (GPT). A 1,000,000-token window and a largest measured context of 805,000; the run
  writes its state after each step. Not taken.
- **Spend of a killed run** (GPT wanted all of it counted; his card of 2026-11-18 takes a void run off the ceiling).
  After the blind review the design counts all but the attempt in flight, and puts that reading of his card to him.
- **An hour with no recorded act** (the blind reviewer's "progress reading each hour"). Taken as a line for the
  Conductor, not as a stop, on the measure of `measure/act_gaps.py`.
- **"Never a third look at the same picture"** (the blind reviewer wants it reworded now). Left to ticket 3, because
  selftests pin the words and the words are true of what is built today.
