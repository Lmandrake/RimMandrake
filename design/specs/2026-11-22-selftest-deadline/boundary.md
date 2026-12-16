# BOUNDARY: the selftest runner's deadline, Design Version 0.1.0

Code: `src/RimMandrake/Utils/run_selftests.py` (`PER_TEST_TIMEOUT_S`, `per_test_timeout`). Tests:
`src/RimMandrake/Utils/selftest_selftest_deadline.py`. Written 2026-11-22 for
`RIMMANDRAKE_GENERALIZE_PIPELINE_REPAIRS_INTO_FEW_PRINCIPLES` (principle 7, a limit names its danger).

## ACCEPTS

- **a-test-file.** A `selftest*.py` file. Its first 40 lines may hold one `# selftest-timeout: N` tag (N whole seconds).

## DOES NOT SURVIVE

- A test that hangs inside a child process the runner cannot kill (a Windows process across interop). The runner kills
  its own process group at the deadline; a process outside it lives on.

## PROMISES (each one is owed a test of the same name)

- **one-hang-guard.** A test with no tag gets the deadline `PER_TEST_TIMEOUT_S`, 6000 s.
- **a-tag-only-raises.** A tag above 6000 s is that test's deadline. A tag at or below 6000 s has no effect: the deadline
  is a hang guard, never a speed bar, so no tag makes it tighter.
- **a-deadline-reads-only-the-header.** The deadline parser consumes at most the first 40 lines. A tag on line40
  counts and one on line41 does not. Reading the tail cannot alter the deadline: the current 2,938 discovered source
  files total41,390,317bytes, of which35,956,160bytes lie after line40 (2026-12-16 read-only measurement).
- **out-of-time-is-unmeasured.** A test that a guard ended reads UNMEASURED, and its reason names the bound. It never
  reads FAIL or CRASH.

## LIMITS

- `PER_TEST_TIMEOUT_S = 6000`, the backstop for a test that spins. Danger: a test in an endless loop holds a worker, and
  the run, with no end. Evidence: a WSL interop launch that never answered read as a hang
  (`INTEROP_RETRY_FIX_EIGHTY_SCRIPTS_LEFT`, 2026-11-03). Longest real run: 599 s (`selftest_maturation_autonomy.py`, PASS,
  at load 45 on 2026-11-24; 36 s alone) [measured]. The two values before this one were tight: 240 s killed real passes of 273 s, 367 s,
  420 s and 526 s, and 600 s (2026-11-22) was 1.1 times 526 s.
- `progress_guard.SILENCE_S = 1800`: a test with no output and no CPU time in its process tree for this long is ended.
  Danger and evidence: the same. Longest silence of a live test: UNMEASURED.
- Speed is a different signal: `run_selftests.py --slowest` names the slow tests, each a candidate for a split. The
  deadline does not. (The store's `selftest.slow_test_flag_s` had no reader and was retired on 2026-12-11.)
- A tag at or below 6000 s is dead text. Nobody deletes the tags of 2026-11-22 for that: a deleted line makes the checks
  of that mod run again.
