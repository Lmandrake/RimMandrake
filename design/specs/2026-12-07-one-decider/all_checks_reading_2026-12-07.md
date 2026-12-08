# Every pipeline check on main: the reading of 2026-12-07 and what repaired each red

Line: RIMMANDRAKE_MAKE_EVERY_PIPELINE_CHECK_GREEN_ON_MAIN. Reason for the full pass: the user's order of 2026-12-07 10:40 PM PST,
"I'd really like to wake up to a fully functional pipeline passing all its internal checks".

## Part 1: the reading before any repair

- Scope of the pass: the 1362 selftest files that are the union of the `pipeline_tests.d` selftest rows, every
  `selftest*.py` under `src/RimMandrake/rimflow/` and every `selftest*.py` directly under `src/RimMandrake/Utils/`, run with
  `python3 src/RimMandrake/Utils/run_selftests.py --no-cache --only <files>`. The pass of all 2455 selftests of the repo was
  stopped after 425 tests: the mods' own tests are not this line's subject, and this clone holds no media files.
- Tree checks of `publish_tree_checks.json` read separately (see Part 2).
- First fault found before any test ran: `run_selftests.py` refused the whole sweep because
  `src/RimMandrake/WreckedMachines/selftest_wm_smelter_cold_art.py` carried `# selftest-tier: offline`, a tier that does not exist.
  Repaired to `default`.

### The reading (1362 selftest files; wall 6080 s; started 2026-12-07 11:20 PM PST; contained in rm-harness.slice, 6 workers)

PASS 1335, FAIL 22, CRASH 3, UNMEASURED 2, SKIPPED 0. The 1362 files include `src/RimMandrake/Utils/run_selftests.py`
itself, which `--only` ran as a test (the name matches `*selftest*`): it started a second full sweep and ended at its
6000 s backstop, UNMEASURED. It is the runner, not a test; it is not counted below. The file `selftest_no_bare_cuts.py`
read red at the end only from bare cuts that other runs landed minutes before.

Reads of each non-PASS test, in a launched helper's environment and in a clean one (a test red only in the launched
environment is a fault of the test: its claim line, `(lease token X).`, differs for a launched run):

| test | first failing line | class | repair |
|---|---|---|---|
| rimflow/acceptance/selftest_control_promise_breaks.py | COULD NOT LOOK: the page's promises and this file's breaks differ (six promises with no break) | the check is out of step with its page | breaks added for the six promises (commit 4c7a8e6678c) |
| Utils/selftest_model_week_limits.py | FAIL ops_watch emits the Fable limit as a point (read the poll, not the fixture) | the test is wrong: `account_usage.write` keeps a later poll | fixture starts latest.json again |
| Utils/selftest_systemd_path_bins.py | tweak.py:603 runs 'claude' by bare name | the code is wrong | `shutil.which` or `~/.local/bin/claude` |
| Utils/selftest_ledger_state.py | FAIL owner-pending (2 items, not 3); token read from a launched claim line | the test is out of step with owner_queue.word_wait (2026-12-04) and with a launched claim line | fixture reason names his walk; token regex |
| rimflow/selftest_filing_gate.py | cmd_file_set calls the gate before the event is written (1347 < -1) | the test searched for `_emit(ev`; the code writes the set with `_write_one(ev` | the test reads either |
| rimflow/selftest_reconcile.py | `release ... --token X).` exited 2 | the test: launched claim line | token regex |
| Utils/selftest_winbuild_stage_lock.py | FAIL the atmos kernel's stage call ran 1 (MSB1001) | the test stubbed `kernel.DOTNET`; the kernel finds dotnet by `_find_dotnet` | stub `_find_dotnet` |
| (the rest: see "Reds still open" below, filled as each is read) | | | |
