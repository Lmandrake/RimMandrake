# Cut the cost of the publish gate now: three possibilities (2026-12-03)

Item `RIMMANDRAKE_CUT_PUBLISH_GATE_COST_NOW_THREE_PLANS_CODEX_REVIEW`. Design Version of the publish door that this
page builds towards: the next MINOR of `design/specs/2026-12-01-publish-door-delta/boundary.md`. The problem and the
measurements are in `00-problem.md`, with one correction below.

## 0. One correction to the problem page (found after it was written)

`00-problem.md` says that 93 percent of the pipeline test time went to tests that the publish's own change did not
select. That number is wrong as a statement about the change. The door writes the reason "stale" or "blind" BEFORE it
tests whether the publish changed a file that the test read. So a test that the change really touches is often
labelled stale. The repair's own replay (`design/specs/2026-12-01-publish-door-delta/replay-2026-12-03.md`, MEASURED on
Archmagi's 35 widest publishes of today) reads:

- old selection, median 222 tests; new selection that charges only the publish's own change, median 170;
- tests whose surviving record names a changed file directly, median 80 (a lower bound; range 13 to 218).

So the wide publishes are wide mostly because they change hub files (`control.py`, `detached_helper.py`,
`maturation_now.py`, `publish.py`), and at the grain of whole files most tests read a hub. Charging a publish only
for its own change is right, but it cuts the median of the widest publishes by about 23 percent, not by 90.

## 1. The cost, as one equation

    wall of one wide publish = wait for a slot + (tests selected x seconds per test) / parallelism + repeats

MEASURED today (19 hours, both machines, `00-problem.md`): 7.1 wide publishes an hour; 211 to 214 tests selected;
17 to 29 seconds per test; parallelism about 1.1 on Archmagi (single checks waited 129.7 summed hours for a per-check
slot while the load was over its line) and about 4.4 on SteveDesktop; slot wait 14 minutes (Archmagi) and 57 minutes
(SteveDesktop) on average; 32 of 135 wide publishes ended with no landing; 16 runs made 88 of the 135.

Each possibility below attacks a different term. They compose.

| term | hours in the window | possibility |
|---|---:|---|
| waiting for a wide slot | 78.8 (52 percent of ALL publish wall time) | A: capacity and admission |
| tests that need not run, or run again on the same bytes | part of 127.7 test-hours | B: work elimination |
| one full pass per publish instead of per cycle | 135 passes | C: amortization |

## 2. How other people avoid this (from memory; the reviewer is asked to verify each against a primary source)

- They key a test result by the content of its inputs and keep it in a shared cache. The same test on the same bytes
  never runs twice, for anyone (Bazel, Buck, Pants, Nx).
- They select tests by a dependency grain finer than a file, down to the functions that a test executed
  (pytest-testmon; Google and Meta's test impact analysis).
- They put a queue in front of main that checks several changes in one pass and lands them together, with a rule for
  the change that breaks the batch (bors, GitHub merge queue, GitLab merge trains, Zuul).
- They keep the check before the merge small and fast (the "ten-minute build"), and run the large tests after the
  merge at the tip, in batches, with a culprit finder, an automatic rollback and a named person who owns a red main
  (Google's TAP and its Build Cop; Chromium's sheriffs and its last-known-good revision).
- They give tests a size and a time limit, and a slow test is a defect of the test.
- They run checks on capacity that is not the developers' own machines, and a queue has priorities: a repair of the
  build goes first.

What we do that they do not:

1. The capacity of the gate was set by a disk (one check tree on an 80 GB volume), not by processors. SteveDesktop
   sat at a load of 3 to 8 on 18 cores while seven publishes waited.
2. The queue is first come, first served, with no recovery lane. The gate's own repair waited 105 minutes in the gate.
3. A result is kept as "the latest record per check tree". A retry, a replay after main moved and a second publisher
   pay the full price again for bytes that already passed.
4. The dependency grain is the whole file. One edited function in `control.py` selects about 200 tests.
5. The form checks run after the long tests, so a fault of form costs a second full pass.
6. Two lints are red on `main` now (MEASURED at `3edd5ff612`: `time_budget_lint.py` on
   `selftest_gemini_scan_census.py:18`, `could_not_look_lint.py` on `maturation_dispatch.py:3095`). Every publish reads
   them again, on its candidate and on its base.
7. The background refresher is stopped by the load that the door itself makes, and it is not installed on
   SteveDesktop at all.

## 3. Possibility A: give the gate the idle processors, and a lane that a repair can always use

Class: capacity and admission. Nothing about what is tested changes.

How it works here:

- **A1. SteveDesktop gets wide slots by processors, not by disk.** Set `RM_TREECHECK_SLOTS=3` and
  `PUBLISH_KEPT_ROOT=<a folder on the 1 TB disk>` in `infrastructure/stevedesktop/testcentre_env.sh`. The 80 GB volume
  then holds no check tree at all. The door already lowers the slots that it uses when idle processor share or free
  memory are short (`treecheck_slots.load_cap`), so the fixed count of 1 guards nothing that the code does not guard.
- **A2. A recovery lane.** One slot and one tree on each machine are reserved for a publish that repairs the gate or
  answers a pipeline incident (`./publish --recovery "<incident or item>"`, logged). An ordinary publish never takes
  that slot. A text-only publish never waits for a wide slot on any machine (`PUBLISH_TEXT_IN_SLOT` goes).
- **A3. Admission.** One wide publish per clone at one time (at 5:23 PM PST one clone held both of Archmagi's slots).
  A publish that waits takes the newest HEAD of its clone when its turn comes. The conflict replay, the form lints and
  the whole-tree checks run BEFORE the wait for a wide slot, so a fault of form is refused in seconds.
- **A4. A floor for the door's checks on Archmagi.** Four per-check slots are always open to door checks, also over
  the load line. The load line guards the machine against a pile-up; a floor of four on fourteen cores cannot make
  one.
- **A5. The stall cannot stay silent.** A timed check reads both machines' queues. A publish that has waited over ten
  minutes while processors are idle makes the check add a slot by itself, up to the processor cap, and write one line
  to the Conductor log with the act taken. A gate repair that has not started in two minutes starts in the recovery
  lane.

What it saves: the pool is the slot wait, 78.8 hours of 151.0 (MEASURED). On SteveDesktop three slots bring the wide
lane from about 105 percent of capacity to about 35 percent (COMPUTED: 3.4 arrivals an hour against 3 x 3.24), and a
queue at 35 percent holds almost nobody. ESTIMATE: at least 80 percent of SteveDesktop's 62.1 hours goes. It saves no
processor time; it uses processors that are idle now.

Cost: A1 is two lines of settings and one full test pass on the new disk to measure its speed (hours). A2 to A5 are
one to two days of door code with tests.

What can break: the 1 TB disk may be slower (UNMEASURED: one pass decides it); three wide publishes may collide on
shared state outside their trees (ports, units, ledgers; Archmagi already runs two, so the common cases are
exercised); more pushes race between the machines. Running publishes keep the slot count that they started with, so
A1 helps only publishes that start after it.

It dominates when: the queue is the cost (today), the processors are idle (SteveDesktop today), and the fix must be
live in hours.

## 4. Possibility B: never run a test for a change that cannot have changed its result

Class: work elimination. The gate stays before the landing; the gate does less.

- **B1. A publish pays for its own change** (coded, item
  `RIMMANDRAKE_CHARGE_PUBLISH_ONLY_ITS_OWN_CHANGE_STALE_RECORDS_REFRESH_AT_TIP`; the Conductor took it out of
  SteveDesktop's queue and is landing it through Archmagi's door now). MEASURED by its replay: median 222 to 170 tests
  on the 35 widest; the narrow half falls much further (to 36 to 68). One background run at the tip owns the rest.
- **B2. Results keyed by content.** Keep every green result of a test under the digest of the exact bytes of every
  file that the test read, instead of only the latest record per tree. Then a retry after a fault of form, a replay
  after `main` moved, a second publisher and the tip run all reuse one result. This is sound under the same
  assumption that a fresh record already rests on: a deterministic test that read the same bytes reads the same
  files again. Tests with a blind read stay out. First step: shadow mode for one day, which only logs each
  would-be hit, so the saving is MEASURED before anything trusts it.
- **B3. A finer grain for hubs.** Record which functions of a file each test executed (a trace on the tip run only),
  and select by edited function. An edit outside any function body falls back to the whole file.
- **B4. No standing red.** Repair the two red lints on `main` tonight. A check that is red at the tip is read once
  per tip by the tip run, with a structured diagnosis; a publish compares against that reading and does not run the
  base again.
- **B5. A time limit for a door test.** A test over 60 seconds is a defect with an owner: 16 tests hold 49 percent
  of one pass on Archmagi, 28 hold 65 percent on SteveDesktop (MEASURED).

What it saves: B1 about a quarter of the widest publishes' tests and most of the narrow ones' (MEASURED by replay,
selection counts only). B2: the pool is the 72 repeat wide publishes of 135 and the 32 attempts that did not land;
ESTIMATE 30 to 50 percent of the remaining wide test time, to be replaced by the shadow measurement. B3: ESTIMATE
3 to 10 times fewer tests on a hub edit; UNMEASURED. B5: up to 24 percent of a pass if those tests halve.

Cost: B1 lands tonight. B4 is two one-line repairs tonight plus a day for the structured reading. B2 is two to four
days with its tests. B3 is three to five days.

What can break: an incomplete read record gives a false green. B1 accepts that loss by decision (a break through a
file that the old record does not name is found at the tip, not before the landing). B2 does not widen that loss.
B3 adds a new way to be incomplete (dynamic dispatch), bounded by its fallback.

It dominates when: processors are the limit (Archmagi today), hubs change often, and runs publish several times.

## 5. Possibility C: one verification pass per cycle, not one per publish

Class: amortization. The number of passes follows the clock, not the number of landings.

- **C1. A train.** When a slot frees, the door takes every waiting wide publish, replays them in order into one
  candidate, runs the union of their tests once, and lands them together. Each car is checked with its predecessors
  (the merge-train rule), so a broken prefix cannot hide behind the batch tip. A red car is refused with its red and
  the rest go again without it.
- **C2. A slow tier after the landing.** The tests over the door's time limit run only at the tip, once per cycle,
  with a culprit search over the landings of that cycle and a launched repair run as the owner of the red.
- **C3. A durable publish job.** `./publish` returns a receipt and the run may end; a service owns the landing, the
  retry when `main` moves and the report on the item.

What it saves: processor time per landing divided by the cars per train. At today's rate a train holds 1.1 to 2.4
cars (COMPUTED: arrivals per service time), so 1.2 to 2 times now, more as the fleet grows; and a queue that cannot
grow without bound. C3 saves the idle agent time, which this page did not measure.

Cost: one to two weeks: queue state, attribution of a red to a car, receipts, and a rule for commit identity.

What can break (this morning's skeptical review, `design/specs/2026-12-03-publish-checks-rethink/`): two changes that
are green alone and red together; a wait of small publishes behind a wide train; the service is a single point of
failure; with C2 a break of a slow test is on `main` for one cycle, and commit `19836b38c778` shows that eight minutes
of a half-finished settings migration on `main` can do harm that a revert cannot undo.

It dominates when: after A and B the lane is still near its capacity, or the landing rate doubles.

## 6. Recommendation

1. **Tonight: A1, B1, B4.** A1 attacks the largest measured term (52 percent of all publish wall time) with two lines
   of settings. B1 is already at Archmagi's door. B4 removes a tax on every publish and makes `main` green.
2. **Tomorrow: A2 to A5 and the shadow mode of B2.** The recovery lane and the alarm are what keep the quoted stall
   from happening again. The shadow log turns B2's estimate into a number.
3. **This week, by the door's own record:** B2 on, then B5, then B3 if hub edits still cost over ten minutes.
4. **C only on evidence:** if, after A and B, the median wide publish is still over ten minutes or the wide lane is
   over half of its capacity.

Targets, read from the door's timing record over one day after each step: median slot wait under one minute; median
wide publish under ten minutes; no publish waits over ten minutes with idle processors; no gate repair waits behind
ordinary work; breaks that reach `main` and are found at the tip, counted and classed by harm.

What would change this recommendation: a first pass on SteveDesktop's 1 TB disk that is over twice as slow (then A1
keeps the trees on the 80 GB volume and takes two slots, 5.4 GB); a shadow hit rate for B2 under 15 percent (then B3
moves ahead of B2); two or more breaks in a week that B1 let through and that did harm before the tip run caught
them (then B1's legacy setting comes back for the files that launch, account, restore or migrate settings).

## 7. Decisions for the owner

1. SteveDesktop's wide slots: keep the one check tree of 2026-11-29, or three slots with the trees on the 1 TB disk.
2. Possibility C: build a train now, or only on the evidence named above.
3. B1's accepted loss: for every pipeline file, or with the old full selection kept for the files that launch runs,
   account for spend, restore state or migrate settings.

## 8. Claims table

A star marks a claim that would change the recommendation if it were wrong.

| # | claim | status | how |
|---|---|---|---|
| 1* | Slot wait is 78.8 of 151.0 publish wall hours | measured | `evidence/door_stats.py` on both timing records |
| 2* | SteveDesktop was at load 2.8 to 8.0 on 18 cores with 6 to 7 publishes waiting | measured | `uptime` and the slot queue, 5:11 and 5:23 PM PST |
| 3* | `PUBLISH_KEPT_ROOT` moves every kept tree off the 80 GB volume | assumed | read `publish.py kept_root()` only; no run |
| 4* | The 1 TB disk is fast enough for check trees | unmeasured | |
| 5* | `load_cap` already lowers the slots in use when processors or memory are short | assumed | read the docstring of `treecheck_slots.load_cap`; no run |
| 6* | B1 cuts the median of the 35 widest from 222 to 170 tests | measured (by the repair's author) | `replay-2026-12-03.md` |
| 7 | 16 runs made 88 of the 135 wide publishes | measured | `evidence/door_stats2.py` |
| 8* | B2's hit rate on repeats and replays is 30 to 50 percent of the remaining wide test time | estimated | no measurement exists |
| 9 | Two lints are red on `main` | measured | ran both at `3edd5ff612`, exit 1 each |
| 10 | 16 tests hold 49 percent of one Archmagi pass | measured | `evidence/door_stats2.py` |
| 11* | Wide service time is 18.5 minutes (SteveDesktop) and 27 minutes (Archmagi) | computed | (wide wall minus slot wait) / wide publishes |
| 12 | Archmagi's checks ran with a parallelism near 1.1 | computed | summed check seconds / (wall minus slot wait) on five examples |
| 13* | Running publishes keep the slot count that they started with | measured | `treecheck_slots.slots_n()` reads the environment of the process |
| 14 | The stale label hides direct readers of the change | measured (by the repair's author) | `replay-2026-12-03.md`, second paragraph |
