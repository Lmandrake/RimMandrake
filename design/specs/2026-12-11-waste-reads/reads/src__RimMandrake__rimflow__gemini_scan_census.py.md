# Whole waste read: gemini_scan_census.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 311.
Read all 173 lines at origin/main `6816d13658dafcf699cb78a0b642fbdd7300cccb` on 2026-12-16 (Work Desktop, macOS). Source SHA256 before:
`528dccc380cdb8c3a89fee3b685cce3fe22138f896fb672127e3627624699889`; after the fix:
`c79cdd3f197ba5bccd852864fcd9987aeb1722fd2c2cbc6d559778b000124f82`.

## Before the read

No reads/ report and no code_review record after 2026-12-11 covered this file. The newest record is a BENCH
record of 2026-12-03 (hash `c3535ae0ea13…`, older bytes). The newest source commit is `75bf94b103` (2026-12-08).

## Recurring caller

The light pass named the Outside Reviewer's Kind 3 job (the scan of unread pipeline files), which runs every cycle.
Confirmed: `src/RimMandrake/rimflow/roles/outside_reviewer.md` §Job kind: scan of unread pipeline files tells the
reviewer agent to run `gemini_scan_census.py --list` as its input, and to print its last line in each hourly report.
No timer or systemd unit runs the file directly, and no Python module imports it (other than its selftest; and
`selftest_monitor_read.py` reads the selftest's text). The path is recurring: at least once per scan cycle and
once per hourly report.

## Measured findings

- **Pair-wise glob matching, wasteful, fixed.** `census` tested every tracked file against every pipeline glob
  with `fnmatch.fnmatch` in an `any()` loop. On this clone: 84,827 tracked files x 506 globs gave 41,883,789
  fnmatch calls, 94% of the profiled time (cProfile 35.2 s total, 34.0 s in that loop). Wall time of the whole
  command (`/usr/bin/time -p`, three runs): 10.12 s, 9.40 s, 9.35 s before; 0.69 s, 0.69 s, 1.06 s after. The
  fix compiles the globs once into one alternation of `fnmatch.translate` patterns (the method that
  `src/RimMandrake/Utils/time_budget_lint.py:283` already uses) and tests each file once. The match answer is the
  same: `--list` output before and after was byte-identical on this clone (`RESULT: 3 left of 2803 matched`).
  New test `t_glob_matching_is_one_pass_per_file` (120 tracked files, 20 globs): 2,641 fnmatch calls on the old
  code (FAIL), 171 on the new (PASS; the remaining calls are the unchanged Tweak receipt glob, one per file).

## Other categories

- Subprocess starts per call: 1 (`git ls-files -z`). Whole-store reads per call: the review records once
  (`read_records`), the flag shards once, each matched file hashed once (2,548 hashes, 0.58 s). None repeated.
- `tweak_unread_files` runs `fnmatch` once per tracked file against one glob (84,827 calls, under 1 s);
  polish, not changed.
- No dead code, second decider or retired requirement found. The `sorted()` in `tweak_unread_files` sorts the
  whole tracked set to read a few receipts; cost under 0.1 s, polish.

## Tests

`python3 src/RimMandrake/rimflow/selftest_gemini_scan_census.py`: before the fix, 21 PASS and the new test FAIL;
after, all PASS. `python3 src/RimMandrake/rimflow/selftest_monitor_read.py` (reads the selftest's tmpdir
prefixes): PASS after.

## NOT READ

The reviewer's run on Archmagi was not measured (WSL, a different tracked count): COULD NOT LOOK from this Mac.
The Archmagi saving is therefore not claimed; the Mac measurement is the evidence. `code_review_status.py` and
`shared_lists.py` were read only where this file calls them.
