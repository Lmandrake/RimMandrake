# The pointer ejection's one-week bar: the reading of 2026-12-10 to 2026-12-16

Item: `RIMMANDRAKE_READ_POINTER_EJECTION_WEEK_BAR_DEC_SEVENTEEN`. Design: `design/specs/2026-12-09-pointer-ejects-a-break/design.md`
(Design 0.2.0 of this folder's `boundary.md`), §The reading that shows the method works. The ejection was switched on at
2026-12-10 12:29 AM PST by 2ab7e2d92f; `python3 src/RimMandrake/Utils/tip_eject.py off` restores the hold.

## Verdict: FAIL. The design returns to the Conductor

| bar (design page, its own words) | reading when it works | reading when it fails | reading of the week | side |
|---|---|---|---|---|
| "the median hold is one pass or less" | median hold at most one pass: 4.5 min (median pass with no red), 10.9 min (90th percentile) | median hold of many passes, as before (82 min by this page's instrument; the design page reads 88) | median hold **52 min** (lower bound 32 min): 5 to 12 passes | FAIL |
| "no day has more than 120 minutes held" | every day at most 120 min | days of 313 to 710 min, as before | **worst day 2026-12-10, 621 min** (lower bound 563 min); 6 of 7 days over 120 min | FAIL |

Both readings stand clearly on the fail side, under both bounds of the instrument (below). The ejection shortened the
holds: the median hold fell from 82 to 52 minutes, a hold took a median of 3 tip-check runs against 10, and the
minutes held per day fell by about 30% (mean 392 over 2026-12-10..16 against 556 over 2026-12-06..09, the same
instrument). It did not reach the bar, because most reds were not ejected: the week has 13 ejections against 44 fall
backs to the hold recorded in the ledger (below): 13 of 57 recorded outcomes (about 23%) were ejections.

## Minutes held per day (PST)

| day | held (hold starts at the start of the red's run) | held (lower bound: starts at the end of that run) | holds started |
|---|---|---|---|
| 2026-12-10 | 621 | 563 | 4 |
| 2026-12-11 | 512 | 305 | 6 |
| 2026-12-12 | 289 | 157 | 3 |
| 2026-12-13 | 421 | 299 | 7 |
| 2026-12-14 | 534 | 428 | 6 |
| 2026-12-15 | 319 | 204 | 6 |
| 2026-12-16 | 51 | 19 | 2 |

34 holds; median 52 min (lower bound 32 min); longest 442 min (2026-12-10 10:43 AM to 6:05 PM, 25 runs, 1 of 21 red
reports ejected) and 329 min (2026-12-14 6:02 PM to 11:31 PM, 25 runs, 0 of 68 ejected).

## Why most reds were held, not ejected

The cause of each fall back is in the tip check's alarm text, which the ledger keeps in the fix tickets' notes
(`not ejected: <cause>`). The 44 distinct (ticket, cause) pairs in `infrastructure/state/ledger/events/` on origin/main
of 2026-12-17:

| cause of the fall back | pairs |
|---|---|
| the revert does not apply cleanly on the tip (a later commit changed the same files) | 31 |
| the revert did not land: it does not replay on the moved origin/main | 8 |
| the reverted tree is not green | 3 |
| the search finds no single break | 2 |

The commonest conflicting files are shared text: `CLAUDE.md`, `.claude/settings.json`, boundary pages,
`northstar_driver/tool_schemas.json`. A whole-commit revert of a commit that also edits shared text conflicts with the
next commit that edits the same text. The same finding, measured over 6 days (146 of 155 ejection failures were revert
conflicts), is on the note of 2026-12-16 of `RIMMANDRAKE_DESIGN_TIP_CHECK_VERIFY_PAST_UNEJECTABLE_BREAK`, the open design
of a verify past an unejectable break (`design/specs/2026-12-15-tip-check-range-in-pieces/analysis.md`).

## The 13 ejections: was a correct commit reverted by a brittle test?

Source: `<RM_ROOT>/tip-check/ejections.jsonl` on Archmagi (15 lines: two ejections each name two checks), and the
commits that restored each change.

| ejected | the red check | what happened after | class |
|---|---|---|---|
| 5826c85823 | selftest_proof_restore_check.py | re-landed b976f869bd with the settings write restored in a finally | real fault |
| bc43239fb4 | selftest_proof_restore_check.py | re-landed 97781affb1 with the restore leak repaired | real fault |
| d2435aac58 | selftest_live_judge_remediation.py | restored a5d6fb0232; the code changed (holder passes `pipe=` only with a reason) | real fault |
| 9f22270a20 | selftest_never_refuse_conductor.py | re-landed c68d6d0756 with 4 files changed | real fault |
| b3cd4dc0b6 | selftest_proof_restore_check.py | restored 2b7c207cd8 with cancellation-safe proofs | real fault |
| 4950b719bf | selftest_certificate_media_entry.py | restored cee4e7b3e2: the commit's own new test faked capture names ending `.png` | real fault |
| 741694b0c1 | selftest_weekly_reds.py, selftest_test_budgets.py | restored 333bd3e22e; the test pinned the weekly unit's argv, which the commit changed on purpose | promise changed, test not changed in the same commit |
| 70e6bfaf42 | lint_reads_failed_before_breaks_accept.py | re-landed d3bb5b7db7 with the MUT lines the lint asks for | real fault |
| 5f78c6cd7f | selftest_static_game_state.py, selftest_range_maps.py | restored 8728255463: the static per-game cache of `ArtFootRegistry.cs` that the check named became a weak table per graphic | real fault |
| 98b4f2a742 | selftest_mod_built.py | re-landed 1e2a37bea5 "without changing census validation" | real fault |
| b46184f680 | selftest_control.py | restored b55d823ed6 without importing maturation in control.show | real fault |
| 572dd8d312 | selftest_range_source_preparation.py | restored 21ab623067 with the test's expectation changed | promise changed, test not changed in the same commit |
| b4a3843689 | selftest_tests_read_no_live_settings.py | restored 9b2e983557: the code unchanged; the commit's own new test case `unmatched_open_cost_problems` inherited the tip check runner's door hooks, and only that case was repaired | correct code, its own new test brittle |

No correct commit was reverted by an older brittle test. One commit with correct code was reverted by its own new
test case, which was brittle: b4a3843689, reverted at 9:44 AM PST on 2026-12-16 and restored 19 minutes later with only
that test case repaired (9b2e983557, 10:03 AM PST). Two ejections reverted a commit that changed a promise on purpose and
left the old test of that promise unchanged. Ten ejections reverted a real fault. One ejection did harm outside the
pointer: a worker reported 741694b0c1 as landed and installed after its revert, and the installed nightly and weekly
units on Archmagi read the reverted text, so the next nightly sweep would have run a clone 32 commits behind
(333bd3e22e; the guard is e4ec103fbf, `job_result.py check` fails a LANDED sha that a tip-check eject took back).

## The instrument

- Source: `journalctl --user -u rm-tip-check.service --since 2026-12-04 --until 2026-12-17 --no-pager -o short-iso` on
  Archmagi, read 2026-12-17 12:15 AM PST. Its summary and ejection lines are kept in
  `reading_pointer_ejection_week_2026-12-17.journal.log` beside this page (2,644 lines), because the journal rotates:
  it no longer holds 2026-12-05 before 3:40 AM PST, which the design page read.
- A run is one summary line `tip_check: tip <sha>, pointer <sha>: ... <n> NEW red (<k> ejected) ... pointer MOVED|stays
  ... in <s> s`. 2,629 of 2,631 summary lines parse; the 2 that do not are COULD NOT LOOK runs of 2026-12-13 (a git
  fetch lock), with 0 selected.
- A hold starts at the first run that reports a NEW red and does not move the pointer, and ends at the end of the next
  run that moves the pointer. The upper reading starts the hold at that run's start (its end minus its seconds); the
  lower reading starts it at that run's end. Minutes are split across days at midnight PST.
- A pass is the time from the start of the first run with work after a move to the end of the next move, with no NEW
  red in between: 801 passes this week, median 4.5 min, 90th percentile 10.9 min.
- Calibration against the design page's own numbers, on 2026-12-05..09: the instrument finds the same 25 holds; median
  82 min (upper) or 80 min (lower) against 88; minutes for 12-06..09 of 600, 492, 449, 684 (upper) against the page's
  555, 503, 492, 710. The upper reading is within 10% of the page's on each whole day; it is the reading of the table
  above. 2026-12-05 cannot be compared: the journal lost its first 3 h 40 min.

## Hold by hold

| start (PST) | end | min (upper) | min (lower) | runs | ejected / NEW reds reported |
|---|---|---|---|---|---|
| 12-10 02:12 | 03:37 | 85 | 75 | 7 | 0/3 |
| 12-10 06:26 | 07:01 | 35 | 15 | 3 | 1/1 |
| 12-10 08:49 | 09:48 | 59 | 47 | 5 | 0/1 |
| 12-10 10:43 | 18:05 | 442 | 427 | 25 | 1/21 |
| 12-11 01:09 | 02:16 | 67 | 55 | 6 | 0/2 |
| 12-11 02:53 | 03:46 | 53 | 40 | 4 | 0/1 |
| 12-11 08:06 | 10:03 | 117 | 63 | 3 | 0/7 |
| 12-11 11:50 | 12:50 | 60 | 26 | 3 | 0/2 |
| 12-11 14:47 | 15:37 | 50 | 15 | 2 | 1/1 |
| 12-11 19:10 | 21:54 | 164 | 105 | 4 | 1/8 |
| 12-12 04:55 | 05:40 | 45 | 15 | 2 | 0/1 |
| 12-12 10:33 | 12:53 | 139 | 80 | 3 | 0/2 |
| 12-12 12:55 | 14:39 | 105 | 62 | 5 | 1/8 |
| 12-13 02:51 | 03:43 | 52 | 33 | 3 | 0/2 |
| 12-13 06:31 | 07:01 | 30 | 16 | 3 | 0/2 |
| 12-13 11:42 | 13:04 | 83 | 65 | 3 | 1/10 |
| 12-13 13:24 | 14:12 | 48 | 38 | 6 | 0/7 |
| 12-13 16:03 | 16:44 | 40 | 34 | 4 | 0/3 |
| 12-13 16:46 | 19:09 | 143 | 105 | 6 | 0/12 |
| 12-13 21:46 | 22:11 | 25 | 8 | 2 | 0/1 |
| 12-14 00:12 | 01:03 | 52 | 30 | 3 | 0/2 |
| 12-14 04:15 | 04:36 | 21 | 9 | 2 | 2/2 |
| 12-14 06:27 | 07:42 | 74 | 53 | 6 | 0/5 |
| 12-14 09:59 | 10:25 | 26 | 12 | 2 | 1/1 |
| 12-14 15:56 | 16:28 | 32 | 14 | 3 | 0/4 |
| 12-14 18:02 | 23:31 | 329 | 311 | 25 | 0/68 |
| 12-15 00:34 | 00:51 | 17 | 8 | 2 | 2/2 |
| 12-15 03:51 | 04:10 | 19 | 15 | 3 | 0/2 |
| 12-15 09:04 | 09:53 | 49 | 20 | 3 | 0/2 |
| 12-15 10:48 | 13:11 | 144 | 122 | 7 | 0/6 |
| 12-15 19:41 | 20:18 | 36 | 12 | 2 | 1/1 |
| 12-15 20:32 | 21:27 | 55 | 27 | 3 | 2/2 |
| 12-16 07:56 | 08:32 | 36 | 12 | 2 | 0/1 |
| 12-16 09:36 | 09:51 | 15 | 7 | 2 | 1/1 |
