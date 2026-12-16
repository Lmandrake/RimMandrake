# Whole waste read: role_clones.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 72.
Read all 416 lines (23,999 bytes) at origin/main `afcdedda70f2df605ae5ce22f8d642a0d3aafea8` on 2026-12-16
(detached waste worker w12, Work Desktop, macOS). Source SHA256 before the fix:
`792b4e762b6b50a1e1388e70a9a83f21f6462bb80aab736591d4601dcc068205`; after:
`cd31969255412ea41b5a65cc9372d53041174d06cf6750ed6f825d09c6fb43ee`.

## Before the read

The newest clean records are 2026-11-29 (`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`, `BENCH.jsonl`);
no `reads/` report covered this file. The flag of 2026-12-12 in `infrastructure/state/code_review/flags/BENCH.jsonl`
("Levelling ignored a failed fetch after publication") matches the source read; this read neither clears it nor
declares the component CLEAN. The source's newest commit was `c68d6d0756c497af6d952d3d024e0c2f5a2aa41f`.

## Recurring callers

- `rm-metronome.timer` phase `dispatch` (owns `rm-dispatcher.timer`) runs `dispatcher.py tick --apply`, which reaches
  `role_launch` prep (`role_launch.py` near line 4304): `make_in_background` and then `level` for each role launch
  that uses its own clone. `level` therefore runs on a timer path, once per eligible role launch.
- Each role unit's ExecStopPost (`role_launch.py` near line 4248) and `rm-artpiped.service` ExecStopPost run
  `role_clones.py land`, which calls `level` again: once per role run's end.
- `role_launch` also calls `sync` (run-now on a concept) and `park_untracked` (a sync refused by untracked files).
- `wrapup.py` and `designer_stage.py` read `is_role_clone` and `missing_why`, which are pure path checks.

## Measured findings

- **Repeated unlanded walks in `level`, wasteful, fixed.** On a clone that holds only commits that are not
  ledger-only (the STRANDED case, which the dispatcher meets on each beat until a person runs the fix line),
  `level` walked `seat_sync.unlanded` three times: once for the land loop, once to decide whether seat_sync runs,
  once for `left`. No land.sh, fetch or seat_sync ran between the walks, so the answer could not change. Each walk
  is a `rev-parse` pair, `git cherry`, `git log` and per-commit `diff-tree`, `ls-tree` and twin checks.
  Measurement (count of git process starts through `subprocess.run` and `seat_sync._run_group`, real git on the
  selftest's temp fixture, old module loaded from `afcdedda70`): 1 stranded code commit, 45 starts before and 17
  after; 3 stranded code commits, 105 before and 37 after. Fix: the first walk is kept and reused; the clone is walked
  again only when land.sh ran with a refusal (land.sh fetches even when it refuses) or seat_sync ran. When land.sh
  published, seat_sync runs and the re-walk is kept, so the landed and twin paths are unchanged.
  `t_a_stranded_clone_is_walked_once_when_nothing_moved_it` (`selftest_role_clone_level.py`) failed with walks=3 on
  the old code and passes with walks=1; the state and fix line are unchanged.

## Other categories

- **Dead code, polish.** `existing()` and the `list` subcommand have no caller: a grep over `src`, `design` and
  `infrastructure` for `existing()`, `role_clones.existing` and `role_clones.py list` finds only this file and its
  own docstring. It is a hand-run listing command named in the module docstring, so it is listed, not deleted.
- **Two deciders of one fact, polish.** "Which role clones are on disk" is computed three ways:
  `role_clones.existing`, `seat_dirt.clones` (os.listdir, `.git` isdir, no NAME_RE) and `clone_pack.role_clones`
  (`.git` is_dir under `<root>/roles`, no NAME_RE). They differ on a directory with a `.git` and a name NAME_RE
  refuses (for example `.making-X` holding a finished clone before its rename): seat_dirt and clone_pack count it,
  `existing` does not. No record shows a wrong answer from this; listed.
- **`level` imports `seat_sync` via `sys.path.insert(0, UTILS)` on each call** (and `_tidy` likewise), adding one
  duplicate path entry per call in a long-lived process. The dispatcher tick is a oneshot process, so the growth ends
  with each tick; polish.
- No unbounded-growth finding: the maker log `ROOT/.<name>.making.log` is appended by each make and read whole by
  `_last_line`, but makes are rare (a missing clone only). Its size on the Linux host: COULD NOT LOOK (macOS here,
  no `/home/mandrake/rm/roles`).
- No stale-requirement finding: the Windows `fcntl` guard is still exercised by `selftest_role_clones_no_fcntl.py`.

## Tests before and after

Before the fix, on unchanged origin/main, all passed: `selftest_role_clone_level.py`, `selftest_role_clones.py`,
`selftest_role_clones_no_fcntl.py`, `selftest_run_now_levels_role_clone.py`. After the new check was added and
before the fix: one FAIL (the new check, walks=3). After the fix all passed, together with
`selftest_ledger_landing.py`, `selftest_designer_chain.py` and `selftest_dispatcher_beat.py`.

## NOT READ

- Live cost on the Linux host (dispatcher beat wall time, how often a clone is STRANDED there): COULD NOT LOOK,
  macOS has no systemd and no `/home/mandrake/rm/roles`. The saving is stated in git process starts per call only;
  no elapsed-time saving is claimed.
- `seat_sync.unlanded`, `land.sh`, `seat_dirt.tidy` and `ledger_landing` were read only where this file calls them.
