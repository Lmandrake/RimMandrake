# Whole waste read: account_plan_mutants.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 214.
Read all 295 lines (29,437 bytes) at origin/main `0c2cf2e5c48a675c69ab3e89150fe34687fc6010` on
2026-12-16 by a detached waste worker (w6) on the Work Desktop (macOS). Source SHA256 as read:
`d06d163b691cf1a93b69c8a72124f415851fc009c750c3cabddcb04498f101d0`. Newest source commit:
`dfa3b227ca6268d9b434a2d09e9fd50cb5456248` (2026-12-08). SHA256 after the repair:
`50ecf97c1f4cef39b2ab1d1b75be241a178cd1e49a396fae981cdf401132e811`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3879`, 2026-12-08.
The 2026-12-03 flag (`flags/OUTSIDE_REVIEWER.jsonl:32`) was unflagged at `flags/BENCH.jsonl:425`
(2026-12-05, rare input). No reads/ report or clean record after 2026-12-11 covered this file.

## Recurring callers

The queue entry has an empty timer chain. Measured with grep over `src/`, `infrastructure/` and `.claude/`:
no timer, service, hook or `pipeline_tests.d/tests/*.json` names this file. The only code reference is the
docstring of `selftest_account_plan.py:5`. The file is a hand-run proof of `selftest_account_plan.py`
(the planted-fault harness of `design/specs/2026-11-24-account-plan-one-file/boundary.md`). It is not on a
timer, landing, launch or store loop, so no cost finding here can be significant.

## Findings

- **Four plants with a lost anchor: the harness was red on origin/main, fixed.** The module refuses
  a plant whose anchor is gone ("anchor found 0 times"), and counts it as MISSED. Measured on unchanged
  origin/main (`account_plan_mutants.py a_dry_pass_acts_on_nothing fault_hand_hold_six_seconds_before_a_pass
  can_use_is_the_one_answer_for_a_new_run`, 172 s): `FAIL (6 of 10 caught, control green)`, rc 1. Each
  anchor was moved by a later change to `account_plan.py`:
  - `a_dry_pass_acts_on_nothing`: `publish_state(...)` became `bm = publish_state(...)`
    (3d8366b3cf, 2026-12-12). Re-anchored to the new line.
  - `fault_hand_hold_six_seconds_before_a_pass`: the per-call `plan_in_force()` in the normal pass became
    `plan_in_force(snapshot)` (d42f11e374, 2026-12-12). Re-anchored to `decide_now`'s call, which is the
    promise's own line ("the rules are read again at each call"). A first re-anchor to the safety-brake
    copy at `decide_brake` was MISSED (0 FAILs): the selftest drives the normal pass, so that copy was the
    wrong target. The `decide_now` plant is caught.
  - `can_use_is_the_one_answer_for_a_new_run` (two plants): the inline freshness test of `can_use` moved
    into `published_decision` (d42f11e374). The two plants now drop the shadow test and the plan-revision
    test there. Both are caught by the selftest lines "nor a shadow pass's" and "nor one of another plan
    revision".
  After the repair, the whole harness ran in five groups (each group has its own control): 31 of 31,
  28 of 28, 29 of 29, 30 of 30 and 26 of 26 caught, so 144 of 144 plants over 96 promises, control green
  each time. Group 3 took 469 s and group 5 took 938 s.
  This is rot (a check that no longer checks what it says), not cost. Nothing runs this harness on a schedule,
  so nothing caught the drift. A standing check is not added here; see the lesson filed with this read.
- **Each plant copies about 78 MB, polish.** `run()` copies `Utils`, `rimflow` and `contracts` for each of
  the 145 runs (144 plants plus the control). Measured: 5,671 files, 78,156,888 bytes, 3.17 s per copy.
  Of this, 1,676 files (12.7 MB) are in `Utils/art`, `Utils/modcheck`, `Utils/pipeline_tests.d` and
  `rimflow/fixtures`, which the account-plan selftest may not need. This was not proven, so nothing was
  trimmed. About 145 × 3.2 s = 7.7 min of copying in a run of more than 40 min. The harness is hand-run,
  so this is polish.

No dead code, no growth without a bound (each copy is removed in `finally`), no duplicate decider and no
retired requirement was found. Every PLANTS entry names a promise that the selftest still prints.

## Tests

Before: `python3 src/RimMandrake/Utils/selftest_account_plan.py` gave `0 FAIL` (rc 0, 32 s). The
mutants harness on the four affected promises gave 6 of 10 caught (rc 1).
After: the selftest is unchanged and still gives `0 FAIL`. The whole harness gives 144 of 144 caught.

## NOT READ

`account_plan.py` (about 3,700 lines) and `selftest_account_plan.py` (3,526 lines) were read only at the
anchors and the test lines that the four repaired plants touch. Each file has its own queue entry.
The whole harness was not run in a single invocation. The tool's background limit stopped one attempt, so
the harness ran in five groups instead. No daily savings are claimed.
