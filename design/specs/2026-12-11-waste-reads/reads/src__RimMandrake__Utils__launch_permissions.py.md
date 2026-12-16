# Whole waste read: launch_permissions.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 35.
Read all 893 lines (43,123 bytes) at origin/main `8db6ce42e256d0950716f68268c51fbf8e72a617` on
2026-12-16 by detached waste worker w7 on the Work Desktop (macOS). Source SHA256 before the fix:
`ff06c8933a19c6ab469479823c8d452590b3f7469f5517bc754f6483a9c020f5`; after the fix (888 lines):
`28d17eb79fa7f6f060e623414f7d653b3ab91564c6951afc29390b725c81403d`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:846`, 2026-12-02,
before the rule date, so the read was owed. The later flag at `infrastructure/state/code_review/flags/BENCH.jsonl:207`
(2026-12-03) remains debt; this historical waste read neither clears it nor declares the component CLEAN.
No `reads/` report or standard-scan finding named this file.

## Recurring callers

- `rm-launch-permissions.timer` (every 2 hours, `OnCalendar=*-*-* 00/2:25:00`) runs
  `launch_permissions.py live` from the Archmagi dispatch clone: one `git ls-files`, the tree scan, one local
  probe and one ssh probe to SteveDesktop, then one overwrite of `ops_watch/launch_permissions.json`
  (or `_failed.json`) with `os.replace`.
- Every `./publish` whose inputs touch `src/RimMandrake/*.py|*.sh|*.ps1|*.service`, `infrastructure/stevedesktop/*`
  or `.claude/hooks/*.py` selects three selftests that each run one whole tree census through this module:
  `selftest_launch_permissions.py` (`scan`), `rimflow/selftest_effort_ladder.py` (`effort_scan`) and
  `rimflow/selftest_job_title.py` (`title_scan`).
- The queue's static timer chain (`rm-clone-return.timer` → `detached_helper.py` → `claude_bounded.sh` → this file)
  is a comment reference in `claude_bounded.sh:114`, not a call: `claude_bounded.sh` does not run this module.

## Measurements (this Mac, Python 3.12, tree at 8db6ce42e2)

- One tree census: `git ls-files` lists 84,453 paths (0.06 s); `wanted` keeps 11,603; each is opened and read whole;
  the word and regex prefilter passes 163; `Py` parses 110 Python files (105 distinct). Wall time:
  `scan` 7.92 s (48 rows), `effort_scan` 5.44 s (44 rows), `title_scan` 5.53 s (46 rows). cProfile of `scan`:
  8.9 s, of which `Py.__init__` 4.07 s (110 calls), `open` 1.41 s and `read` 0.76 s (11,609 calls each).
- `selftest_launch_permissions.py` whole run: 15.7 s wall.
- `live` on this Mac: COULD NOT LOOK. The probe reads `/proc` and `/mnt/c/...`, which macOS lacks, and the
  timer's machine (Archmagi) and SteveDesktop were not reached from this worker.

## Findings

- **Dead code, dead, fixed.** `import glob` at module level (line 17) had no use: the only `glob.glob` calls are
  inside the `PROBE` string, which imports its own `glob`. `cs_sites()` (line 529) had no caller:
  `git grep -nE "\bcs_sites\("` over the tree at 8db6ce42e2 found only its definition (the scan calls `_cs_sites`
  directly through `source_sites`), and no page, skill or test names it. Both are deleted. No new test: the change is a
  deletion, and the three selftests that import the module read the same verdicts before and after.
- **Three censuses of one tree in one publish, wasteful, listed.** `scan`, `effort_scan` and `title_scan` each do
  the whole read above, in three selftest processes, when a publish selects all three (their input globs are the
  same). Measured cost: 7.92 + 5.44 + 5.53 = 18.9 s per such publish on this Mac, of which two censuses (about
  11 s) recompute `read_one4` rows that the first already had. Not fixed: one shared census crosses three test
  processes and needs a cache or a merged test, which changes what each check reads. The 2026-12-04 test-diet
  record (`design/specs/2026-12-03-publish-gate-cost/05-test-diet.md`) already names these censuses as candidates
  for background rows; this read adds the measured sum.
- **A parse repeated through the module loader, wasteful, polish.** In one `scan`, 5 files are parsed twice
  (`job_title.py`, `art_eval/runner.py`, `coverage_judge.py`, `detached_helper.py`, `role_launch.py`): once as a
  source and once by `module_loader` to follow a call, because the loader's cache does not hold the source's `Py`.
  Measured: the five repeat parses cost 0.136 s of an 8 s census (under 2%). Polish.
- **Two deciders of the permission verdict for one argv, duplicate-decider, listed.** `proc_verdict` (running
  processes) and `Py.verdict` (argv lists, also used by `_json_sites`) decide the same fact by different code.
  They differ on `["claude", "--permission-mode=bypassPermissions", "-p", "x"]`: `proc_verdict` reads SKIPS,
  the JSON/argv reader reads LACKS; and on `["claude", "doctor"]`: the argv reader treats `doctor` as NOT A SESSION
  (it is in `NOT_SESSION`), `proc_verdict` and `text_verdict` read LACKS. No call site in the tree produces the
  `--permission-mode=` joined form (`git grep '"--permission-mode='` finds only `proc_verdict` itself), so the
  first is a rare input; a running `claude doctor` would read LACKS on the timer. Not fixed: making one call the other
  changes what the live check reads.
- **Unbounded growth: none found.** The timer overwrites one reading file each run; nothing appends.
- **Stale requirement: none found.** `claude_fleet.ps1`, read by `PROBE`, is still written by
  `infrastructure/stevedesktop/bootstrap.ps1:525`; `EXCEPTIONS`, `EFFORT_EXCEPTIONS` and `TITLE_EXCEPTIONS` are
  each checked for staleness by the scan itself.

## Tests before and after

- `src/RimMandrake/Utils/selftest_launch_permissions.py`: GREEN, 83 PASS, 0 failed, before and after.
- `src/RimMandrake/rimflow/selftest_job_title.py`: GREEN before and after.
- `src/RimMandrake/rimflow/selftest_effort_ladder.py`: RED, 1 failed, before and after, the same way:
  `the tile lines: ... got: UnknownModel("model 'claude-fable-5-2': its env var ANTHROPIC_DEFAULT_FABLE_MODEL is unset
  ...")`. Pre-existing on unchanged origin/main on this Mac (an environment variable this machine's settings lack);
  not caused by this change.
- `launch_permissions.py repo` after the fix: `OK: 3 EXCEPTION, 3 NOT A SESSION, 30 SKIPS, 12 WALLED`.

## NOT READ

- `live` on Archmagi and SteveDesktop: COULD NOT LOOK from this Mac (no `/proc`, no `/mnt`, no route run).
- The timer's actual firing history and wall time on Archmagi: not measured.
- The imported modules `settings_source.py` and `job_title.py` were not read whole; only their uses here.
