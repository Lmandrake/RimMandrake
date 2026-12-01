# What the outside reviewer said, and what was done with each point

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

## Where the reviewer and this run disagree

- **Headroom at the ceiling.** The reviewer wants a safe interruption path. This run reads a 1,000,000-token window
  and a largest measured context of 805,000, and keeps the rule "write your state after each step". No concrete case
  on this model was given.
- **Spend of a killed run.** The reviewer wants it counted. His card of 2026-11-18 says a void run is taken off the
  ceiling. The card stands; the design changes it only for a look that our own fault spoiled.

## What a blind reviewer should still attack

`review_brief.md` beside this page. The parts that changed most after the critique are the least read: the two new
stops of the loop, the room, and "one writer of a file at a time".
