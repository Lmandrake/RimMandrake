# Whole waste read: outside_review_lander.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 57.
Read all 646 lines (30,576 bytes) at origin/main `56f25c3dcd6d317f8b79de9e649010fa649da430` on 2026-12-16
by detached waste worker w1 on the Work Desktop (macOS). Source SHA256 before the repair:
`6ee6b9596f33089604381a769b23cf55a78d24487764c3e013eaf8a58130d83e`; after it (671 lines):
`9deef23b52e6a2006373c1017f5c0ac28a6f1419e1635530345edf0be8aca117`.

## Before the read

The newest clean record for this file is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`, 2026-12-08
(before nothing later than 2026-12-11); the flag in `infrastructure/state/code_review/flags/BENCH.jsonl` stays.
No `reads/` report covered the file. This historical waste read neither clears the flag nor declares the file CLEAN.

## Recurring caller

`src/RimMandrake/Utils/systemd/rm-outside-review-land.timer` (every 15 min, 96 beats a day) runs
`outside_review_lander.py tick --apply` in the Archmagi dispatch clone. Each reader ticket's effect also runs
`outside_review_lander.py settled`, which plans once. The queue's static chain via `rm-clone-return.timer` →
`detached_helper.py` → `control.py` names this module too. Enabled timers were not read (macOS: no systemd here):
COULD NOT LOOK.

## Measured findings

- **One ls-tree and one show for each file read, wasteful, fixed.** Origin holds 310 `outside-review/*` branches
  (`git for-each-ref`, 2026-12-16), every one of them classed `landed`. One `plan(fetch=False)` over them on this clone,
  with `_run` counting calls: 2,480 git processes, of which 954 `ls-tree` and 904 `show` were `blob()` reads of single
  files (953 blob calls). Elapsed 56–93 s per plan on this Mac (two runs). The repair reads all files of one branch
  with one `git cat-file --batch` call, main's texts with one more, and the receipts with one more. After: 895 git
  processes (272 `cat-file`, 1 `ls-tree`), 19.6–26.5 s, and the plan dict JSON-equal to the old module's plan on the
  same 310 real branches (`cmp.py` loaded the old module from git HEAD beside the new one). The 96 beats a day thus
  start about 152,000 fewer git processes. `t_file_reads_take_one_git_call_per_branch` failed on the old code with 30
  file-read calls for four branches, and passes on the new code with at most seven; the plan's classes, joined records
  and log are unchanged in that test. Promise added to `design/specs/2026-11-30-outside-review-lander/boundary.md`.
- **Every landed branch is re-read on every beat, unbounded-growth, listed.** Nothing deletes a landed
  `outside-review/*` branch or remembers a tip already classed `landed`, so each beat still runs one `merge-base` and one
  `diff` per branch (620 of the 895 calls) and reads all 310 again. Branch tips by commit date: 84 on 2026-11-30, 51 on
  12-01, 33 on 12-02, 121 on 12-08, 1 on 12-13; the count only grows. The fix is a policy choice (delete landed
  branches on origin, or keep a tip→class cache in the state directory with its invalidation rule); deleting remote
  branches removes history, so it is not made here.

## Polish

- `_need` imports `re` again inside the function though the module imports it at the top (`outside_review_lander.py`
  `_need`): taste, no cost on the path.

## Other categories and unknowns

No dead-code finding: `blob()` is still called by `on_origin`; `FLAGS_SHOW_A_READER_UNTIL` still decides tips older than
door order 19 (three closed READ_FIX branches). No duplicate decider or retired requirement met the evidence bar.
`named.json` and `filed.json` in the state directory grow one key per waiting tip and are read whole each beat; their
sizes on Archmagi were NOT READ (the machine's dispatch state is not on this Mac). The live publish, the ticket filing
and the timer on Archmagi were not exercised.

## Tests

`python3 src/RimMandrake/rimflow/selftest_outside_review_lander.py`: before ALL PASS (103 checks, 3 m 05 s);
after ALL PASS (107 checks, 1 m 47 s).
