# Whole waste read: selftest_account_plan_double_switch.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 194.
Read all 1,006 lines (56,481 bytes) at origin/main `da1d17a6eabf7fc53718ff54dfb351d851afa03f` on
2026-12-16 by detached waste worker w11 on the Work Desktop (macOS). Source SHA256:
`377ce61dfb4f642c73b95687f1e36a2e764fed8c5766e6052c290c54a1da74bc`. The source's newest commit was
`783c8e42e9ef3174529ce28272a61063676530d0` (2026-12-03).

## Before the read

No report in `reads/` covered this file. The only code-review records for this path are the flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:275` (2026-12-03, replay of an already-met request) and
clean records for its two `pipeline_tests.d` JSON wiring files dated 2026-12-05. These are all before 2026-12-11, so the
read was still owed. This historical waste read does not clear the flag.

## Callers

- No timer chain (queue.json `timer_chain: []`); no `.timer` or `.service` file names it.
- The `./publish` door runs the default suite when a declared input changes
  (`src/RimMandrake/Utils/pipeline_tests.d/tests/Utils.selftest_account_plan_double_switch.py.json`: inputs
  `account_plan*`, `account_actuator.py`, `account_end.py`, this file and the account-plan boundary page; budget 6 s).
  The nightly census `design/specs/2026-12-11-tests-earn-their-place/inputs/nightly.json` lists it as 32.0 s.
- No module imports it. `--grid` and `--probes` have no caller in code or timers; only a lesson and a bundle
  name `--grid` as a hand-run acceptance check.

## Measured findings

- **Wall time of the door run, not this file's waste.** The default suite ran three times on this Mac:
  3.98 s, 3.79 s and 4.28 s real time, rc 0, 34 `ok` and 0 FAIL each time. A wrapped timing run counted 755 calls to
  `account_plan.decide()` taking 4.04 s of a 4.19 s run, and 762 calls to `legacy_view` taking 0.019 s. So
  production `decide()` costs about 96% of the time and the selftest's own code about 0.15 s. Under cProfile
  the top internal time is `account_plan.rule_of` (2,023,272 calls), `_run` and `step_alive`. That cost belongs to
  `account_plan.py`'s own read. A change here (fewer passes, or a coarser `step_s`) would change what the
  checks read, so it is not a small fix. Listed, not fixed.
- **`legacy_view` on every pass, polish.** `simulate` computes `legacy_view(plan, f)` on every 300 s pass but only
  reads it on a `switch` decision. The cost measured above is 0.019 s per suite run. Polish.
- **Dead code, polish.** An AST walk counts zero uses of `fmt_sw` (line 310), and a repo grep finds no other
  reference. The `run_default` body imports `io`/`redirect_stdout` twice (lines 656–657 and 786–787). Both are
  harmless and 4 lines in all. Polish, not removed.
- **Growth with no bound: none.** All state is per-call locals or the `TMP` scratch folder, which `atexit`
  removes. After three runs, 0 `selftest_account_plan_double_switch_*` folders were left in `/tmp`.
  `FAILS` grows by one per failing check and lives for one process.
- **Two deciders of one fact: none of significance.** `simulate` copies the actuator's drain and switch
  bookkeeping (notice, markers, `state["stopped"]`) instead of calling `account_actuator._check`. This is the simulator's
  stated design (a fake clock with zero live writes), and it calls the real `decide`, `legacy_view`, `pull_waits`,
  `manual_switch` and `_close_met_requests`. No drift between the copy and the actuator was measured.
- **Retired requirement: none.** `run_probes` states that its 7 probes were promoted into the default suite by
  ORDER 18, and it now just runs that suite. The mode is kept for its documented CLI and has no caller. Polish.

No finding is significant: none is on a timer, loop or launch path, and the one `./publish` path cost is owned
by `account_plan.py`.

## Tests before/after

No code changed. Default suite: 0 FAIL at origin/main `da1d17a6ea` (three runs, figures above).

## NOT READ

- `--grid` (1,440 scenarios; the docstring records 526 s on SteveDesktop, 2026-12-03) was not run here. It
  has no recurring caller. Its wall time on this Mac: NOT MEASURED.
- The 32.0 s nightly figure was not reproduced. The nightly runs on Linux, and this Mac has no systemd. COULD NOT LOOK.
- `account_plan.py`'s `rule_of`/`_run` cost is that file's own read; it was profiled, not audited.
