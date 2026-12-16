# Whole waste read: selftest_mod_next_equivalence.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 265.
Read all 265 lines (12,857 bytes) at origin/main `fb6892fc38cc0a6510ac0613211e76fbe10a49fb` on 2026-12-16,
by detached waste worker w12 on the Work Desktop (macOS). Source SHA256 before the fix:
`3b4cbe0a20753e2b02e0dd23033a6241d1e3b2a2e517dbe2f5bda8ad290d46de`; after:
`569c517f1b4cd132fd1ea4f7d58ba99c9103c26f5a220e0b0eee37172b4d9797`.

## Before the read

The older review is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1275` (2026-12-03), not flagged.
No reads/ report or clean record dated after 2026-12-11 covered this file. The source's newest commit was
`e27539d743` (2026-11-23).

## Recurring caller

The queue lists no timer chain. The file is a landing-path test: `pipeline_tests.d/tests/rimflow.selftest_mod_next_equivalence.py.json`
runs it when `design/specs/2026-11-22-mod-next/recorded_inputs.json` or `infrastructure/state/control/acts.jsonl` changes.
Every control act changes `acts.jsonl`, so a `./publish` that carries a `pipe` act runs this test.
`design/specs/2026-12-11-tests-earn-their-place/tests.tsv` records 277 tip runs, median 121.65 s.
`design/specs/2026-12-06-archmagi-load/measurement.md` names this test as the top `jbd2_log_wait_commit` contributor (27 of 113 samples).
Only these two records give the cadence; nothing on this Mac was measured for it.

## Measured findings

- **Wasteful work, a git subprocess per comparison pair, fixed.** `t_pipe_why` already stubs the parts of `control.why` that
  do not affect the verdict (`game_lines`, `to_run_text`), but not `asserted_text`. That tail was added after BASE
  (`dfb4ce69bc` has no `asserted_text`) and calls `conductor_assert.count_line`, which runs `git` (`commit_now`, `rerun_relation`).
  `why_class` reads only the head of the line, so the tail changes no verdict.
  cProfile on the first 30 revisions (546 pairs): `why` took 29.8 s, of which `asserted_text` took 22.9 s; subprocess.run ran 109 times and took 20.5 s.
  The whole run makes 9,114 pairs. Fix: the new path's `asserted_text` is stubbed like the other tails. A new check
  counts `conductor_assert.count_line` calls over the pairs. The check failed on the old code with 546 calls on the
  30-revision slice and passed with 0 after the fix. Slice wall time went from 30.6 s to 7.0 s.
  The whole test on this Mac took 609.78 s real before the fix and 154.38 s after.
  The output was identical apart from the new check line: the same 9,114 pairs, the same four classed differences, 0 failed.

## Other categories

- The temp control store per distinct switch table: 434 stores over 610 revisions. Each comparison needs its own switch
  table, and the `seen` set already skips repeated tables. Not waste.
- `old_source` runs `git show` twice per run (overlay and control). Bounded, not waste.
- `record()` runs only by hand with `--record`. It is not on a recurring path. Its fixture keeps sorted counts and does not grow with history.
- `pipeline_tests.d` declares `"seconds": 30` for a test whose median is 121.65 s. That is a budget mismatch, not this file's waste. Listed here, not changed.
- No dead code, no second decider of one fact, and no requirement that has gone. `CLASSED` cases are still printed as PASS lines on live data.

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_mod_next_equivalence.py` exited 0 with 0 failed, real 609.78 s.
After: the same command exited 0 with 0 failed, real 154.38 s. A test-first variant without the stub failed the new count check (546).

## NOT READ

The Linux tip-check timing after the fix is UNMEASURED: this Mac has no /proc or systemd, so the archmagi I/O profile
could not be repeated. The remaining 154 s were not profiled past the 30-revision slice.
