# Whole waste read: selftest_test_budgets.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 189.
Read all 3,978 lines (241,575 bytes) at origin/main `4f52ee052da5a8edde6f7bcf0c14fe3c9271bd1d` on 2026-12-16,
09:30 to 10:05 AM PST, by detached waste worker w7 on the Work Desktop (macOS). Source SHA256:
`75953ddb1b89bd0a8e6e0795963c1fff79046ba431d04dc69c3881b0220ee6cd`. The queue recorded 3,942 lines; the file has
grown 36 lines since the queue was built.

## Before the read

The newest clean records are dated 2026-12-05 and 2026-12-06 (`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`,
four 2026-12-05 records and five 2026-12-06 records for this path). None is dated after the 2026-12-11 rule date, and no
`reads/` report covered this file, so the read was owed. The newest source commit is `7485e69daa` (2026-12-15).

## What the file is and who runs it

The file is the selftest of `design/specs/2026-12-04-test-time-budgets/boundary.md`: 85 `t_*` cases over `publish.py`,
`test_budget.py`, `tip_check.py`, `tip_eject.py`, `treecheck_slots.py`, `verified_pointer.py`, `run_selftests.py`,
`seat_sync.py`, `nightly_room.py`, `nightly_scope.py` and `pointer_pull.py`. It holds no production logic.

Recurring callers: it is a pipeline test row (`src/RimMandrake/Utils/pipeline_tests.d/tests/Utils.selftest_test_budgets.py.json`,
inputs the boundary page and `rm-selftests-weekly.service`). The landing door selects it when a change touches those
inputs or the file itself, and the tip check (`rm-tip-check.timer`) and the nightly or weekly pass
(`rm-selftests-nightly.timer`, `rm-selftests-weekly.timer`, through `nightly_scope.py`) run it as a selected or left-out
check. A landing is therefore a significant path for its cost. `selftest_tests_earn_their_place.py:537` imports it as a
module and reads its names; it does not run its cases.

## Measurements

All measurements were taken on this Mac with a load average of 16 to 22 on 16 CPUs (`uptime` during the runs), so
the wall-clock figures carry that load.

- **Whole run:** `/usr/bin/time -l` of the file through a per-case timer: 328.4 s wall, 33.1 s user, 71.3 s sys,
  peak RSS 335 MB, rc 1. An earlier report measured 359 s
  (`reads/src__RimMandrake__Utils__door_reads_refresh.py.md`). The row's `"seconds": 60` is read only by
  `publish.py:1684` for `form: true` rows; this row is not a form row, so the door fits it by its recorded median.
  The 60 is a stale label, not a limit (polish).
- **Where the time goes:** a `subprocess.Popen` counter over a whole run counted 4,866 starts across the 20 most
  common kinds. Seconds are the summed wall time of each kind:
  1,086 `git rev-parse` (34.6 s), 650 `git diff` (22.1 s), 374 `git worktree` (24.1 s), 289 `git push` (170.7 s),
  285 `git commit` (25.1 s), 168 `git fetch` (81.2 s), 93 `git clone` (56.7 s), 258 `python3` checks (10.4 s),
  308 `powershell.exe` (0.0 s: absent on macOS, refused at once). Pushes to a local bare origin measured
  0.18 to 0.32 s each by hand at the same load, against 0.59 s each inside the run. The concurrent check pools
  of the code under test overlap their own git calls, so the summed seconds exceed the wall time.
- **Per case:** the five slowest cases took 32.8 s (`t_tip_check_moves_the_pointer_to_the_commit_before_a_break`),
  21.5 s (`t_tip_check_ejects_a_break`), 20.1 s (`t_tip_check_reads_a_landed_fix_first`), 16.5 s
  (`t_tip_check_clears_its_alarm_on_green`) and 14.4 s (`t_tip_check_ejects_only_a_clean_green_revert`).
  The same case run alone on the same tree took 71.7, 25.5, 23.2 and 18.8 s across four runs. The spread comes from
  load, not from the code.
- **Fixtures:** `tip_fixture()` (init a bare origin, clone it, then one commit and one push) measured 0.68 s median and
  1.27 s at most over 8 builds. `shutil.copytree` of the same fixture took 0.18 s median. The file builds a fresh git
  fixture 73 times (`tip_fixture`, `_checks_fixture`, `_two_check_fixture`, `runner_fixture` call sites).
  `cProfile` of the slowest case put 78.5 s of 96.1 s in `select.poll`, the wait on git children. Python work was small.

## Findings

- **Fixture rebuilds, wasteful, listed (not fixed).** Each of the 73 fixture builds runs git `init`, `clone`,
  `commit` and `push` again for byte-identical starting repos. A built-once template that is copied per case would
  save at most about 0.5 s per build, about 36 s per run (measured 0.68 s against 0.18 s). This repair is not small,
  for two reasons. A copied clone keeps an absolute `origin` URL to the template, so each copy needs a `remote set-url`
  and a fresh bare origin. The 16 `runner_fixture` cases also depend on two pushes with distinct shas. The repair also
  changes the fixtures of 60 or more cases. Nobody measured whether the door's median for this row falls below what
  it would otherwise defer. Most of the wall time is per-case git traffic that each case's claim needs (land, push,
  tip check over a worktree), not repeated work. Listed for a Workshop decision; no ticket was filed under §Touching
  code has a cost, because the fix is not known to be worth the touch.
- **Dead code:** none found. An AST pass found every one of the 85 `t_*` functions in `main()`'s list and every
  helper referenced at least once.
- **Two deciders, stale requirement, unbounded growth:** none found. The file appends only to its own temporary
  root, which `main()` removes in `finally`. The file pins `rm-selftests-weekly.service` text and real
  `publish_tree_checks.json` and `Utils.boundary_check.py.json` rows on purpose, as wiring guards that name their
  incidents.
- **Polish:** the `"seconds": 60` label on the row (see Measurements). The module makes its temporary root at import
  (`TMP = tempfile.mkdtemp(...)`, line 21), and only `main()` removes it. An importer that does not run `main()` leaves
  the folder: this read's own profiling harnesses did. `selftest_tests_earn_their_place.py:535` also imports the module, uses
  its fixtures, and never removes `STB.TMP` (a grep of that test finds no `rmtree` of it), so each run of that test
  leaves one folder. Eight `selftest_test_budgets_*` folders (11 MB) were under the macOS temp root during the read. Some came
  from this read and some from other workers running the same test, so only the one this read could name as its own
  was removed. Per `code_review.md`, a leaked temporary folder with no live write is polish.

## Tests before and after

No code changed. `python3 src/RimMandrake/Utils/selftest_test_budgets.py` on unchanged origin/main: rc 1, 84 PASS
and 1 FAIL, `t_nightly_yields_to_the_machine_line` ("a nightly's door checks under the line run beside each other:
3 ran, 1 at once"). The case also failed twice when run alone. The failure is pre-existing: two earlier reports
recorded it the same way (`reads/src__RimMandrake__Utils__door_reads_refresh.py.md`,
`reads/src__RimMandrake__Utils__test_budget.py.md`). Its subject is `publish._run_tree_checks` with `nightly_room`
under this Mac's load, not this file's waste. It is not attributed further here.

## Not read or not measured

- The `powershell.exe` path of `rimflow/machine_line.py::_read_windows` (308 starts per run): COULD NOT LOOK on its
  real cost. On this Mac the start fails at once (0.0 s), and on the WSL runners it starts a real process. The cost
  belongs to `machine_line.py`, which the code under test reaches, not to this file.
- Run time on the Linux runners (Archmagi, SteveDesktop), cgroup or `/proc` paths, and systemd units: COULD NOT LOOK
  from macOS.
- How often the door, tip check and nightly select this row per day: not measured, so no daily savings figure is
  claimed.
