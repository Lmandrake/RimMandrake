# Whole waste read: job_clone_return.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 102.
Read all 336 lines (16,484 bytes) at origin/main `9490ed2cb3c65cb86210d9bec542c5c8d175a402` on 2026-12-16
by detached waste worker w12 on the Work Desktop (macOS). Source SHA256 as read:
`dc4f96e0fdedb1fbc5eb206a78dbaee6263e219ccdfe5f19dd5192db6314e24b`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:368`, 2026-12-01, before the
rule date, so the read was owed. The flags at `infrastructure/state/code_review/flags/BENCH.jsonl:167` and
`infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:58` remain debt; this read neither clears them nor
declares the component CLEAN. No `reads/` report covered the file. The source's newest commit was `397ab305cc`.

## Recurring callers

- `rm-clone-return.timer` (hourly, `OnUnitInactiveSec=1h`; Archmagi via `src/RimMandrake/Utils/systemd/`, SteveDesktop via
  `infrastructure/stevedesktop/clone_return/`) → `detached_helper.py return --all` (line 5485) → `return_strays()` and
  `return_ended()`, each calling `return_clone` once per clone.
- Launch path: `run_codex_job.py`, `run_gemini_job.py` → `finish_job` → `return_clone` at each job end;
  `codex_lane.py:2941` and `outside_reviewer_keeper.py:618` import it too.

## Findings

- **sys.path grew by one entry per return, wasteful, fixed.** `return_clone` ran an unguarded
  `sys.path.insert(0, <rimflow>/../Utils)` on every call, while four other sites in the file guarded the same insert
  with a differently spelt path, so the guards never matched the unguarded entry. Measured here: 10 calls to
  `return_clone` added 10 entries to `sys.path`; in the selftest, 5 more returns and one `return_strays` added 6
  entries and left 7 copies of Utils. Each extra entry is one more directory that every later failed import in the
  sweep's process searches. The five sites now share one guarded `_utils_on_path()` on one resolved path.
  `selftest_stray_cx_return.py` check `repeated returns add no sys.path entry` failed on the old code
  (`(6, 7)`) and passes on the new.
- **Repeated live-use checks per clone, wasteful in count, listed.** Counted in the source: one `return_clone`
  calls `keep_reason` 4 times (lines before fetch, after fetch, after bundle, after the borrower map, plus one more
  before removal: 4 in total), and each `keep_reason` starts one `systemctl --user list-units` and walks all of
  `/proc`. An ended clone in `return_ended` adds one more `keep_reason` in `retry_gate`: 5 `systemctl` starts and
  5 `/proc` walks per clone. The repeats are time-of-check guards around slow steps (fetch, bundle), so merging them
  changes what the check reads. Not small; not made.
- **Borrower map built once per clone, wasteful in count, listed.** `return_ended` builds one
  `scratch_reap.Borrows()` for its gates, and `return_clone` builds another for each clone before removal: N+1
  borrower walks for N ended clones; `return_strays` builds N. Passing the gate's map in would remove the fresh
  reading taken just before deletion, which changes what a check reads. Not small; not made. The walk's cost:
  COULD NOT LOOK (the scratch roots and `/proc` do not exist on this Mac).
- **Two fetches per ended clone, wasteful in count, listed.** `retry_gate` runs `git fetch` + `git cherry`, then
  `return_clone` runs them again: 2 fetches and 2 cherries per freed ended clone. Same reason as above: the second is
  the return's own fresh check. Not made.

No dead-code, duplicate-decider or stale-requirement finding met the evidence bar: every function has a caller
(searched `grep -rn job_clone_return src`), and `WHOLE_JOB_HANG_S` is read by `run_codex_job.py`,
`run_gemini_job.py` and `outside_reviewer_keeper.py`. The file appends to no store; `clone_retry.json` and
`done.json` are rewritten whole per job, so no unbounded growth.

## Tests

Before and after the fix, on this Mac:
`selftest_stray_cx_return.py` PASS (new check FAIL before, PASS after); `selftest_stop_hold.py` ALL PASS;
`src/RimMandrake/Utils/selftest_work_disk.py` ALL PASS. `selftest_conductor_jobs.py` fails identically before and
after (`/proc/self/cgroup` absent on macOS): pre-existing, platform. `selftest_filing_gate.py` shows the same 3
FAILs before and after (live role run facts, two cli.py inherited-unit cases): pre-existing, unrelated to this file.

## NOT READ

The `systemctl`, `/proc`, borrower-walk and fetch costs could not be timed here: COULD NOT LOOK (macOS). No timer
run, real clone return or Linux selftest was exercised. `clone_park`, `run_store`, `scratch_reap` and `work_disk`
were read only at the call boundary.
