# Whole waste read: selftest_blind_readers_fix.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 220.
Read all 415 lines (23,236 bytes) at origin/main `b63de54cab4636c0f0c94ed3dda13b22fc227443` on
2026-12-16 by detached waste worker w1 on the Work Desktop (macOS). Source SHA256:
`d8b10078ab28984c877b1937389ffe198d2ada0999a3e3794db146f3c1d15570`; newest commit touching it
`7a8dfaa32b4883e706747c8d9d8b57f5ed7fda53`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:4100`, 2026-12-10,
before the rule date; no report in `reads/` covered the file, so the read was owed. The file is not flagged.

## Callers

The queue's static timer chain for this file is empty. No `.timer` or `.service` under
`src/RimMandrake/Utils/systemd` or `infrastructure/` names it. Its callers are test runners only: the pipeline
test row `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_blind_readers_fix.py.json`
(declared 0.5 s, input `design/specs/2026-11-25-blind-readers-fix/boundary.md`), run at `./publish` when that
input changes, and the nightly list (`design/specs/2026-12-11-tests-earn-their-place/inputs/nightly.json:3280`:
7 runs, 0 failures). No finding here sits on a timer, loop or launch path, so none can be significant by the method.

## Measured findings

- **Control store acts per run, measured, not waste.** `with_cov` lifts and restores three coverage limits with
  `CJ.CS.set_values` and no explicit store. Against a store restored from `acts.jsonl`, one plain run added
  12 acts (1207 -> 1219), all "selftest lifts/restore selftest coverage stops". The process is a test process
  (`control.test_process()` True by argv), so `control.db_path()` gives a per-process temp store that `atexit`
  removes: with no `RM_CONTROL_DB`, the path was `/var/folders/.../rm-control-selftest-*/control.db`. The live
  export holds 0 of these acts (`grep -c` on `infrastructure/state/control/acts.jsonl`). No live write; listed.
- **Wall clock, measured.** Plain run: 3.21-4.38 s real, 0.36 s user. Under cProfile, 1.67 s of 2.30 s was four
  `git -C <temp root>` calls in `conductor_assert.commit_now`, reached through `maturation.read_exit` from
  `t_the_blind_exit_reads_the_chain`. A second timed pass of the same four calls took 0.158 s in total, and a
  single such call on a non-repo temp dir took 0.024-0.099 s; the 1.67 s was a cold-start outlier, not a
  repeatable cost. The calls are production behaviour of `read_exit`, not of this file. Listed.
- **`--mutants` reruns the whole suite per mutant, measured, polish.** 10 mutants x 14 tests: 16.30 s real, all
  mutants caught. Only on request (`--mutants` is not in the pipeline test row). Running only each mutant's own
  tests would cut it, but it is off every recurring path. Polish, not changed.
- **Redundant runner swap, counted, polish.** `t_the_coverage_judge_may_fix_and_its_second_reader_reads_only`
  (lines 250-255) swaps `CJ.default_runner` and also passes `runner=` to `CJ.llm_reader`, which uses
  `runner or default_runner` (`coverage_judge.py:1366`); the swap is never read. One dead assignment pair; it
  guards nothing but costs nothing. Polish, not changed.

No duplicate decider, unbounded growth or retired requirement was found: the fixtures live in temp roots
(`tempfile.TemporaryDirectory`, `selftest_own_dirs.own_dir_for_run`), and the 14 tests map to the 13 promises
of the boundary page (the outside reviewer's `boundary_check.py` reading of 2026-12-08).

## Tests

Before (no change made): `python3 src/RimMandrake/rimflow/selftest_blind_readers_fix.py` ->
`PASS selftest_blind_readers_fix (14 of 14)`, rc 0; with `--mutants` -> 14 of 14, no missed mutant, rc 0.
No code changed, so there is no after run and no fresh read.

## NOT READ

The imported modules (`maturation.py`, `maturation_autonomy.py`, `coverage_judge.py`, `concept_tree.py`,
`designer_stage.py`, `selftest_wrong_check_fixed_in_sitting.py`) were read only at the lines cited. The Linux
runners (systemd timers, `/proc`) were not observable on this Mac: whether any enabled unit runs this test on a
cadence is COULD NOT LOOK beyond the static chain above.
