# The last-verified pointer ejects a break; it does not hold every commit

Design Version 0.2.0 of the test-time-budget design (`design/specs/2026-12-04-test-time-budgets/boundary.md`, which is 0.1.0).
Item: `RIMMANDRAKE_DESIGN_POINTER_THAT_EJECTS_A_BREAK_NOT_HOLDS_ALL`. The user accepted the proposal in the Conductor window.
This page is the design. The boundary page of 2026-12-04 gets the promises; the code follows the promises.

## What stays

The user's choice of 2026-12-04 stays: a commit lands first, inside the 120 s of the publish door (`./publish`, `src/RimMandrake/Utils/publish.py`), and the last-verified pointer guards the
runner clones. The pointer, the runner overlay and the tip check's passes stay.

## The measured fault

Source: the tip check journal from 2026-12-05 00:02 to 2026-12-09 22:44 PST (1,221 runs) and the door's timing record of 72 hours.

| Reading | Value |
|---|---|
| Time the pointer was behind main | 60% of wall time |
| Of that, inside a hold by a new red | 36% of wall time: 25 holds, median 88 min, longest 318 min |
| Of that, with no red | 24% of wall time: 141 episodes, median 10 min, 90th percentile 22 min |
| Minutes held by a red, per day, 12-05 to 12-09 | 313, 555, 503, 492, 710 |
| Check-runs the door selected and deferred | 48% (26,164 of 54,363); 543 of 909 code publishes deferred at least one |
| Check-seconds a publish with deferrals needs / the door spends | median 529 / median 202 |
| The timed suite | 507 tests; sum of medians 3,725 s; median test 1.5 s |

The lag with no red is short. The hold is the fault. One break holds every later commit, and the dispatcher runs the pointer's code,
so each repair that landed after the break waits too. A hold is long for four measured reasons:

1. A model worker writes a fix forward (about 30 min) before the pointer can move.
2. A pass declares one new red per run. Three reds on one tip took three runs (2026-12-09, 7:49 PM to 8:53 PM PST).
3. A pass pinned on an old tip ends before the tip check reads a fix that landed after that tip.
4. `selftest_lane_sweep.py` ran alone for 700 to 870 s in each pass of 2026-12-09. The same test takes a median of 20 s at the door.

One red of 2026-12-09 was no break: `selftest_designer_mend.py` read the live Codex meter and went red when Codex had no quota left.
No commit could be at fault, and the pointer was held for that red too.

## The method

### 1. A new red ejects its breaking commit

- The tip check confirms a new red, then finds its break with the search that exists (the first commit of `pointer..tip` at which
  the check reads red, its parent green).
- The tip check then reverts that one commit on main by itself: one revert commit, landed through the door's bypass, with a subject
  that names the reverted commit, the red check and the first line of the red output.
- Before the revert lands, the tip check runs on the reverted tree: the red check, and each check that the reverted paths select.
  All must read green, or red only where red on main before. If not, the revert does not land.
- The tip check reopens the item of the reverted commit (the item whose close names that sha; else the item in the commit subject;
  else the fix ticket of the check, as today). The note gives the red output, the revert's sha, and the way back: revert the
  revert, repair, publish. Nothing is lost: the commit stays in history.
- The pointer then moves by the ordinary rule on the next tip, which holds the revert.
- The fall back is today's method, whole: the hold, the alarm, the fix ticket, the rescue at once. The tip check falls back in
  four cases: the search finds no single break; the revert does not apply cleanly; the reverted tree is not green; the break is
  a revert that the tip check itself made. There is no revert of a revert: the danger is two runs that undo each other without end.
- A commit that the tip check has ejected once is never ejected a second time for the same check inside 24 hours; the second red
  falls back to the hold and the Conductor log names both. Danger guarded: a worker that lands the same break again in a loop.
- Each ejection writes one Conductor log line: the commit, its item, the check, the revert's sha.

### 2. A red with no breaking commit never holds the pointer

- When a new red is confirmed, the tip check also runs the check on a checkout of the pointer's own commit, in the same run.
- Red at the pointer's commit too: no commit of the range caused the red. The cause is the test, the machine or an outside state
  (a meter, a clock, a live setting). The check is recorded as red on main with the cause class `no-break`, its fix ticket is
  filed as today, and the pointer is not held for it.
- Green at the pointer and no single break found: the fall back of part 1 (the hold).

### 3. One run handles every red of a pass, and a landed fix is read at once

- A run confirms each red of its pass in the same run, and searches and ejects each. The confirmations and the searches run past
  the budget, as the alarm does today; they are short (the tests that went red on 2026-12-09 have medians of 1 to 123 s).
- A new red holds the pointer, and a later commit on main touches the red check or its inputs. Then the next run reads the red
  check on the newest tip first, before the pinned pass goes on. Green there clears the hold.

### 4. Fewer breaks land, and no check takes a run alone without cause

- The door orders its fit to run the most selected checks inside the budget: edited checks and `door_first` guards first as
  today, then shortest median first. A simulation over 544 publishes with deferrals ran 26% of the deferred check-runs in the same
  check-seconds. The score order stays for the tip check.
- `selftest_lane_sweep.py`: find why the test takes 700 to 870 s in the tip check's tree and 20 s at the door, and remove the
  cause. If the cause cannot be removed, the test moves to the nightly with the reason on its row.

## What the method does not promise

- A break that two commits cause only together is ejected by its later commit. The earlier commit stays.
- A brittle test can eject a correct commit. The commit lands again with the repair of the test. The design accepts that cost: the publish door would
  have refused the same commit if the door had run that test.
- A revert that conflicts with later work is not forced. The hold of today takes over.

## Offline simulation: yes

Each rule is a function of a commit range, check results and a git tree. The tests use fixture repos: a range with one break; a
break with later commits on the same lines (no clean revert); a check red at the pointer's commit; three reds on one tip; a revert
whose tree is red; a second ejection of the same commit; a red caused by a revert of the tip check.

## The reading that shows the method works

After one week live: the minutes per day that a new red holds the pointer, from the same journal. The bar: the median hold is one
pass or less, and no day has more than 120 minutes held, against 313 to 710 before. A worse reading returns the design to the
Conductor with the journal.
