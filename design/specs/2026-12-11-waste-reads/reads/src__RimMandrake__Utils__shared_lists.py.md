# Whole waste read: shared_lists.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 117.
Read all 310 lines (12,877 bytes) at origin/main `f87840816b36893f7b127a73871f155a043e4335` on 2026-12-16
(detached waste worker w10, Work Desktop, macOS). Source SHA256 read:
`4bc7f0c845078fa93d65962746e0ebc1c547725d40d81094bc23b452567432f4`; after the fix:
`6bbe677b08cd3ba2d30492f5f74ac5af0d014910ebb548063481da6d4c9fb920`.

## Before the read

The source matched origin/main. The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:270`, 2026-12-01; the flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:379` (2026-12-05) is older than the rule date. No read in
`reads/` and no clean record after 2026-12-11 covered this file, so the read was owed.

## Recurring callers

- **Landing path.** `src/RimMandrake/Utils/land.sh` runs `land_door.py <rev>` on every helper landing
  (RM_ROLE_UNIT set), and `rm-seat-tidy.service` runs `land.sh`; `land_door.py` calls
  `read_pipeline_tests_at`. `src/RimMandrake/rimflow/tweak.py::pipeline_at` calls it on every `./tweak`.
- **Readers of the checkout.** `publish.py`, `nightly_scope.py`, `boundary_check.py`, `time_budget_lint.py`,
  `could_not_look_lint.py`, `failure_counter_lint.py`, `known_results_rerun.py`, `new_machinery_review.py`,
  `gemini_scan_census.py`, `store_write_census.py` call `read_pipeline_tests`, `need_pipeline_tests`,
  `read_boundary_pages` or `digest`. The queue's timer chain is `rm-clone-return.timer` → `detached_helper.py` →
  `fresh_read_beside.py`, which imports only `PAGES_DIR`.

## Measured findings

- **One git subprocess for each row file, wasteful, fixed.** `read_pipeline_tests_at` ran one `git ls-tree` and
  then one `git show <rev>:<path>` for each of the 1,092 files of `pipeline_tests.d` at origin/main: 1,093 git
  starts and 42.3 s wall clock for one read (measured on this Mac, counting calls in the passed `git` function).
  Every helper landing and every `./tweak` paid it once. The fix asks `ls-tree -l` for each blob's size, prints the
  blobs with one `git show` per 100,000 bytes of arguments (`SHOW_ARG_BYTES`; the danger it guards is E2BIG, and
  1,092 rows take about 125 kB, so 2 calls), and splits the output by those sizes. When the printed text is not the
  blobs' bytes (git text mode changed a CRLF row, or a size is missing) the chunk falls back to one `git show` per
  row, as before. After: 3 git calls and 1.03 s with the `land_door`-style runner, 0.91 s with tweak's
  `publish.run` runner, and the returned dict equals both the old result and `read_pipeline_tests` of the checkout.
  New test `t_the_git_tree_reads_in_two_git_calls` (promise `the-git-tree-reads-in-two-git-calls`, added to
  `design/specs/2026-11-30-shared-lists-one-file-per-row/boundary.md`) failed on the old code with 18 calls for a
  16-row tree and passes with 2; it also checks a CRLF row and an empty committed row (`Unreadable`, named).

## Other categories

- Dead code: `write_pipeline_tests`, `write_boundary_pages` and `_clear` have no non-test caller
  (`git grep -l '\bwrite_pipeline_tests\b'`: 10 selftests only; `write_boundary_pages`: `selftest_boundary_check.py`
  only). They are fixture writers behind the page promise `write-then-read-is-equal`, so not dead by the method.
- `main` reads both folders (1,653 files, 0.84 s for the pipeline folder) before every command, including
  `add-file`; it is a hand-run tool and the read names a broken folder first by design: polish, not a Problem.
- No duplicate decider or retired requirement met the evidence bar; the retired single-file refusal still guards
  branches from before the split and is a page promise.

## Tests

- `python3 src/RimMandrake/Utils/selftest_shared_lists.py`: ALL PASS before (old test set) and after (41 checks).
  The new test against the old module (file swapped in place): 1 FAIL, `the git tree is read in two git calls`.
- `python3 src/RimMandrake/Utils/selftest_land_door.py`: rc 0 after.
- `python3 src/RimMandrake/rimflow/selftest_tweak.py`: rc 1 both on unchanged origin/main and after, the same way
  (`Install strace beside bwrap before running an offline Tweak`): pre-existing on macOS, not caused by this fix.
- `code_review_status.py check src/RimMandrake/Utils/shared_lists.py`: CLEAN, 8 of 8 promises.

## NOT READ

How many times each caller of the checkout readers reads the folder in one run (`publish.py` and the lints) lives
in those files and was not measured here. The landing-path saving on the Linux hosts (git start cost differs
from macOS) is COULD NOT LOOK from this Mac; no daily saving is claimed beyond the per-call counts above.
