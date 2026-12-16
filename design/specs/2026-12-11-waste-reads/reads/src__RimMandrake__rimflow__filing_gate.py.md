# Whole waste read: filing_gate.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 56.
Read all 529 lines (30,736 bytes) at origin/main `56f25c3dcd6d317f8b79de9e649010fa649da430` on 2026-12-16
(07:30–07:55 PST), on the Work Desktop (macOS) by detached waste worker w11. Source SHA256 before the fix:
`65f8a74f20c235dd2c2547f0a1ed0044f5a0e1f7658613e6cbed2fd7e872f00a` (unchanged at origin/main
`222b012721ca26fe571ecab46f9d8a8cb80d2ba5`; newest source commit `6a9f83ff50b348d41c415739121eaa9447ca3048`).

## Before the read

No reads/ report covered this file. The newest clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:551`, 2026-12-02; the flag at
`infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:60` (2026-12-08, six acts) remains debt. This historical
waste read neither clears the flag nor declares the component CLEAN.

## Recurring callers

- `cli.py::_filing_door` calls `at_door` on every `rimflow file`, `file-set` and `spawn` (`cli.py:2145`): the path of
  every launched helper run that files work.
- `detached_helper.finish` (`filing_refusal_lines`, `detached_helper.py:4135`) and `job_clone_return.finish_job` call
  `run_end_lines` at each run end; the queue's timer chain is `rm-clone-return.timer` → `rm-clone-return.service` →
  `detached_helper.py` → this file.
- `.claude/hooks/filing_refusal_before_stop.py` (Stop hook) reads `unresolved`; `set_down_judge.py`,
  `set_down_calibration.py`, `left_open_continue.py`, `whole_jobs.py` import it.

## Measured findings

- **Run facts read for classes that never use them, wasteful, fixed.** `at_door` called `facts_fn()` for every helper
  filing that was not the owner's or a program's. `facts` reads every detached run record (`DH.all_records`), asks
  systemd (`systemctl --user show`, 30 s guard) or the run's host of each launching or running record, loads the
  Dispatcher state, and reads the run's own launch record. `decide` uses those readings only for the classes
  `files-held` (live units) and `other-mod` (mod folders, own mod). Count in the ledger shards at `56f25c3dcd`: of
  1,494 filings with a `not_now` record, 634 are programs (no read before or after), 85 are `files-held` or `other-mod`
  (the read is needed), and 775 (`independent` 566, `no-tool` 92, `fix-unknown` 61, `owner-act` 56) paid the full read
  for nothing; every refused filing with no `--not-now` or an unknown class also paid it (refusals are not in the
  ledger: count NOT READ). The door now reads the facts only when the `--not-now` class is in `FACT_CLASSES`.
  `t_the_door_reads_the_run_facts_only_for_a_class_that_needs_them` failed on the old code with 3 reads for 3
  filings that need none, and passes with 0; the two classes that need the facts still read them once each and file.
  Wall time per avoided read: COULD NOT LOOK on this Mac (`DH.all_records` raises `OSError: [Errno 30] Read-only file
  system: '/mnt'`, and there is no systemd); the cost scales with the number of records and live units on a Linux host.
  New promise on the page: `design/specs/2026-11-24-filing-gate/boundary.md`
  §the-door-reads-the-run-facts-only-for-a-class-that-needs-them.
- **A false page line, fixed (text only).** The page's ACCEPTS `the-mod-folders` named two folders; the code
  (`facts.mod_exists`) checks four (`design/concepts`, `src/RimMandrake`, `src/RimStarWars`, `src/RimUtinni`). The page
  line now names all four.

## Other categories

- **Dead code.** Every top-level function and constant has a reader (search: `grep -rw <name> --include=*.py` over the
  clone). `judge_log_path`, `_proc_argv`, `words_check` and `_evidence_left` are read only inside this file;
  `CLASSES` is read by `selftest_filing_gate.py` and by `rimflow file --help` text. No finding.
- **Duplicate decider.** `refusals_of` and `read_refusals` both parse the refusal file, but answer different questions
  (every unresolved row of one id for the judge vs. the open set after resolutions); `refusals_of` skips bad JSON lines
  while `read_refusals` refuses the file. Polish: no input was found where they give conflicting answers to the same
  question.
- **Unbounded growth.** `<state>/filing_refusals/<unit>.jsonl` and `<state>/set_down_judge/<unit>.jsonl` are per-unit
  and append-only; one unit's file is read whole at each of its own filings and at its run end. Per-unit files end with
  the run, so one reader's cost is bounded by that run's filings. Live sizes: COULD NOT LOOK (the state folder
  `/mnt/d/ClaudeWork/rimmandrake/dispatcher` does not exist on this Mac).
- **Small repeats, polish.** `after_filed` reads the refusal file once (via `unresolved`); `_judged` reads it once more
  through `refusals_of` before the judge: two reads of one small per-unit file per filing, which are dwarfed by the
  judge's model call.
- **Stale requirement.** None found: `FILING_DOORS` filtering of old `note`/`wait` defer rows is still exercised by
  `t_old_defers_do_not_leave_filing_refusals` and by historical rows a run's file can hold.

## Tests

`python3 src/RimMandrake/rimflow/selftest_filing_gate.py`: before the fix on origin/main source, 3 FAIL (plus the new
test: 4); after, 3 FAIL. The 3 are pre-existing on unchanged origin/main and Mac-only: `facts` cannot list
records (`/mnt` is read-only), and `run_unit` reads `/proc` (none on macOS; the page's LIMITS names this host case).
`selftest_stop_hold.py` and `selftest_order_signals.py`: PASS before and after.

## NOT READ

The timing of `facts` on a Linux host with real run records; the live sizes of the refusal and judge logs; the
count of refused filings (they are not ledger events); `set_down_judge.py` itself (another queue entry); the
behaviour of the Stop hook on a live run.
