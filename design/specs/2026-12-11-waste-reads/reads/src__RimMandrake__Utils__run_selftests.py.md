# Waste and rot: `src/RimMandrake/Utils/run_selftests.py`

Queue position 11, whole read: all 1,844 lines, origin/main `be99e6cad07d82491624197040a65edb0734278d`;
source commit `cd88ea05493061aac6e4a1babbf2636cbdefe144`, SHA-256
`daa48435354f58b0e0bbf4bc1dd06b0f76b6cc38e875913b12930ed945f1fc2e` before repair.
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Preflight

2026-12-16 01:17:30 PST: hook silent, origin fetched, local source matched origin/main. Current review records show
Dec2clean evidence followed by BENCH flag356 on Dec4; no newer source whole/clean read in review or standard-scan
records. Flag356 remains. Only this ticket's service, the read refresh timer and same-job door-check scopes ran;
parent owned scene.py analysis and earlier unit publication. No other ticket worker owned this file. No review
status, ledger or central queue was changed.

## Measured Problem and local repair

`_run_one_in` calls `per_test_timeout` before each real test subprocess, on `--only`, full runs and nightly runs.
The parser called `path.open(...).readlines()[:40]`: it read and allocated the entire file to inspect40lines.
The existing `_head` helper already supplies the same40lines via an iterator. The local fix reuses `_head`.
No new cache or dependency reader was introduced.

Read-only measurement on all current discovered source files: 2,938 files, 41,390,317 source bytes; their first40
lines total5,434,157bytes; 35,956,160bytes are unused tails. This is the corpus cost if all those tests actually run;
cache hits, tiers and scope can reduce the selected set. These are UTF-8 source bytes consumed by the parser, not
measured physical disk reads (buffering may read ahead), and not a claimed elapsed-time saving.

Before repair the real corpus deadline mapping SHA-256 was
`06b145d12f14b03d34ff9ea3cabf7a684b72f4772316d66e464f38af272ae699` (sorted JSON path→seconds mapping).
After repair the same2,938files produce that exact digest. Source contents were real local files; no copy of
operational settings or test execution was needed. The synthetic counter fixture has20,000lines, with the tag at
line40or41: red-first consumed20,000lines in both cases while returning the correct deadlines; after repair it
consumes40or fewer, preserving9000forline40 and the6000defaultforline41. Existing missing-file/default/raise-only
and real timeout-verdict tests stay green.

## Other paths and unknowns

Discovery does one traversal per configured root; no directory search runs per test's status. The quick mode uses
per-process dependency and content-hash memoization; it remains a conservative precheck, while recorded PASS caches
have different provenance and audit roles. No concrete divergent answer was shown that makes them a duplicate
decider. Full-suite locking and memory admission guard documented measured contention, not an arbitrary wait.
The test's own temporary directory is removed on completion. Retention growth in shared results/cache stores,
cache hit share, current full-sweep elapsed cost and peak memory were not measured. No other significant waste or
rot was established in this whole read. No clean-code verdict or unflag follows from this report.

## Validation and landing

- Red-first `t_a_deadline_reads_only_the_header`: both cases failed with20,000lines consumed.
- `python3 src/RimMandrake/Utils/selftest_selftest_deadline.py`:4/4pass, including actual child deadline and verdict.
- `boundary_check.py design/specs/2026-11-22-selftest-deadline/boundary.md --tests src/RimMandrake/Utils/selftest_selftest_deadline.py`:4/4covered.
- Real corpus before/after deadline digest equal as above.
- Tests write only disposable local fixtures; no full suite, model, game or live ledger mutation was run.
- The repair landed as `41d71a36d72d2560e4d0e3910d77d0be2998b631`; its required fresh read is complete. Source flags remain debt.

## Structured local finding

```json
{"id": "deadline-header-reading", "class": "problem", "reason": "wasteful", "page_entry": "run_selftests._run_one_in -> per_test_timeout before every selected test launch", "why": "The parser consumed all 20000 fixture lines for a 40-line header; iterator reuse consumes at most 40 with identical deadlines, including the full 2938-source corpus deadline digest.", "fix": "41d71a36d72d2560e4d0e3910d77d0be2998b631; selftest_selftest_deadline.py::t_a_deadline_reads_only_the_header RED then GREEN"}
```
