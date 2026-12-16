# Whole waste read: selftest_flight_frames.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 248.
Read all 292 lines (15,029 bytes) at origin/main `4d361fa0e45fbea083d8c0604ab5cde30c03ca6c` on 2026-12-16.
Source SHA256: `388bc652ba0307f13557a7c59416485b30ea9fd0508f2a9b4959899ac70e7575`.
Reader: detached waste worker w11 on the Work Desktop (macOS).

## Before the read

The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1449` (2026-12-05/06), before
the rule date, so the read was owed. No `reads/` report covered this file. The queue entry is not flagged and has an
empty timer chain. The newest source commit is `67f74bd8a4` (2026-12-03).

## Recurring callers

No timer, service or import reaches this file. `grep` over `src/RimMandrake/Utils/systemd` and `infrastructure/*/`
found only ledger, review-log and closed-item prose. It runs as a selftest: by `run_selftests.py` and at `./publish`
when one of its declared inputs changes (`pipeline_tests.d/tests/Utils.selftest_flight_frames.py.json`:
`flight_frames.py`, `scene_cond.py`, `conds.py`, `art/selftest_flier_frames_present.py`; declared 1 second), and
by hand. Whether the nightly runs it: NOT READ (`nightly_scope.py show` not run). Enabled timers: COULD NOT LOOK
(no systemd on this Mac).

## Findings (none significant; no fix made)

- **Asset-audit check walks the source tree and builds a git repo, wasteful, polish (listed).**
  `t_the_asset_audit_names_a_missing_texture` calls `F.kind_of("RM_Skiralim")` (the whole-tree Defs walk already
  listed in the `flight_frames.py` read) and `_audit_in_a_clone_without_pictures` (git init, commit, sparse-checkout).
  Measured in one process on this machine under load average 17–21: `kind_of` 2.34 s, the sparse-clone helper 1.35 s,
  the whole check 14.3 s on its first (cold) call; the other nine checks together took under 0.01 s. Whole-script wall
  time over five runs: 1.22, 1.57, 2.72, 3.22, 4.34 s (above the declared 1 s). The cost is paid once per selftest run at a
  landing that touches its inputs, not on a loop or timer. Not fixed: the real-flyer and slim-clone cases are the
  check's promises, and replacing the real lookup with a fixture would change what the check reads.
- **Check count stated in two places is stale, rot, polish (listed).** The docstring says "Ten checks" and the
  summary prints the literal `10 checks passed`, but a passing run prints 12 `ok` lines (the extra checks in
  `t_a_landing_that_keeps_a_flying_picture_fails` and `t_a_flight_never_seen_for_one_loop_is_not_judged`). Measured: 12
  result lines. Affects only the summary text a reader sees; no decider reads it.

No dead code, duplicate decider or retired requirement met the evidence bar. Temporary files and directories are
removed in `finally`/context managers; nothing grows across runs.

## Tests

`python3 src/RimMandrake/Utils/selftest_flight_frames.py`: rc 0, "10 checks passed" (12 ok lines), before and after
(no change made).

## NOT READ

`flight_frames.py` and `scene_cond.py` themselves (read separately; see `src__RimMandrake__Utils__flight_frames.py.md`);
nightly scope; time on the Linux pool machines.
