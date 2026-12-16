# Whole waste read: selftest_own_cgroup.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 217.
Read all 529 lines (26,991 bytes) at origin/main `24c21f433dc722c57c01d48b12a39d94e4bcea96` on 2026-12-16
(Work Desktop, macOS, detached worker w8). Source SHA256 before the fix:
`32707b0a6169d3213735703697b0dc950a26fd8cf5fdc2e7adc7528dc4e09248`; after the fix (541 lines):
`5fc16501d92c90cdc32678dc73d321fb5b4707412341417b199ce30fc3e9547d`.

## Before the read

The newest review record is the flag at `infrastructure/state/code_review/flags/BENCH.jsonl:185` (2026-12-02).
No clean record is dated after 2026-12-11, and `reads/` had no report for this file, so this read was owed.
This historical waste read neither clears that flag nor declares the component CLEAN.

## Recurring callers

The queue lists no timer chain. The file's caller is `./publish`, through
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_own_cgroup.py.json`. That record runs the
selftest on every landing that touches one of its 14 declared inputs, among them `maturation.py`,
`list_dispatch.py`, `detached_helper.py` and `maturation_dispatch.py`. These files change often, so this is a
landing path. The same record states a budget of 2 s.

## Findings

- **Per-commit git starts in the history fixture: wasteful, fixed.** `t_history_reads_and_the_filing_use_it`
  built its 35-commit fixture with three `git` subprocesses per commit (`add -A`, `commit`, `rev-parse`): 105
  starts. These were measured by wrapping `subprocess.run`. Over two runs they took 12.3 s and 8.4 s of the test's
  12.5 s and 8.8 s. The test's reads of the fixture (`git log` ×3, one `rimflow --help`) took under 0.3 s.
  The fixture is now one `git fast-import` stream that writes the same 35 commits: the same file, contents,
  author and committer times, messages and order, with `--export-marks` giving each commit's sha. The new check
  ("the 35-commit fixture is built in one git start") failed on the old code with 105 starts and passes with 1.
  The four history checks after it read the same windows and pass unchanged.
  Whole-file wall time, alternating old and new runs, 3 each, machine load average about 20: old 25.08 / 15.91 /
  13.48 s, new 6.61 / 5.74 / 6.60 s.
- **The remaining time over the 2 s budget: listed, not fixed.** After the fix, `t_launch_preflight_runs_apart`
  takes about 3.4 s and `t_clone_and_landing_children_use_it` takes 0.4 to 4.5 s (measured per test). The first one
  runs `ticket_preflight` twice over the real ledger: once in-process and once as a child process. That is its
  promise, an equality between the two reports. Making it smaller would change what the check reads, so it is
  not a small fix.
- **Dead code:** none found. All 13 `t_*` functions are called from `main()`. On Darwin the two service tests are
  skipped by design, because they need systemd. `service`, `alive`, `Fake` and `with_fake` are each used.
- **Two deciders:** none. The file is a test and decides no fact for the pipeline.
- **Growth with no bound:** none. The file writes only under its `mkdtemp` folder and removes it at the end of
  `main()`.
- **Stale requirement:** none. Each test names a live promise of
  `design/specs/2026-11-24-tick-children-own-cgroup/boundary.md` or a named tick-memory item.

## Tests

`python3 src/RimMandrake/rimflow/selftest_own_cgroup.py` before the fix: `0 of 51 checks failed`, exit 0, 17.4 s.
After the fix: `0 of 52 checks failed`, exit 0, in three runs.

When `t_launch_and_lint_children_use_it` runs outside `main()`, it reads the live control store through
`role_models.model("builder")`. On this Mac it raised `RoleUnreadable`, because there is no control.db. The
per-test timings above therefore used a temporary store restored from `acts.jsonl` (`RM_CONTROL_DB`). The
whole-file runs through `main()` passed without that store. This is a live read, not a live write, so it is
polish under the selftest-hygiene rule.

## NOT READ

The two systemd service tests (`t_child_leaves_the_service_cgroup`, `t_child_dies_with_its_service`) did not run:
COULD NOT LOOK on macOS, which has no systemd and no `/proc`. Their wall time on a Linux seat was not measured.
The fixture change was not run on a Linux git. `fast-import` is in every git release that the seats use, but
that is a guess (~95%), not a measurement.
