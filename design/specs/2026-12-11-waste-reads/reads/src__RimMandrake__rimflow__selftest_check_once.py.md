# Whole waste read: selftest_check_once.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 221.
Read all 453 lines (23,062 bytes) at origin/main `534bbae5480322870e00b10505d9fbeacfc8356f` on
2026-12-16 on the Work Desktop (macOS), by detached waste worker w10. Source SHA256:
`6dfc0c2eaf12e49d1436b8d566d4d539d827c9a48de605247c9af7df38e7a4c6`.

## Before the read

The file exists. The old clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1468`
(2026-12-05), with the same SHA256 as the file read here. The flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:117` (2026-11-28) was unflagged at line 330 (2026-12-04,
test gap). No `reads/` report and no clean record after 2026-12-11 covered the file. The newest commit on the
file is `603ad47c909e6d7b5f01322c55b9e53cc55273ff`.

## Callers

The queue records no timer chain for this file. The callers are:

- `./publish`, through `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_check_once.py.json`
  (budget 12 s; inputs: the check-once page, `check_reads_hook/sitecustomize.py`, `list_effect.py`,
  `list_dispatch.py`, `list_shape.py`). This is a landing path, run only when one of those inputs changes.
- The nightly, through the same record.
- `boundary_check.py`, through `src/RimMandrake/Utils/boundary_pages.d/2026-11-27-check-once.boundary.md.json`.
- No Python module imports it (`grep -rn selftest_check_once --include=*.py src`: only `check_once.py`'s docstring).

## Findings

- **Wall time over the record's budget at high load, polish (listed, not fixed).** Measured wall: 16.2 s, 14.8 s and
  10.1 s on three full runs at load average 16–22 on 16 cores; user CPU 1.4 s, sys 1.2 s. The time is spent waiting
  on child processes, not computing. Per test: `t_a_check_whose_reads_cannot_be_named_runs_every_time` 10.5 s,
  `t_a_result_is_kept_until_a_read_file_changes` 8.8 s, shape 3.9 s, parallel 2.1 s, both-timers 1.6 s,
  unmeasured 1.9 s (one loaded run; sums exceed one full run because load varied). One full run makes 60
  `run_many` calls and 54 fake-check executions; one cold `run_many` of one trivial check costs 0.08–0.10 s
  against 0.04 s for a bare `python3 -c pass`. Each execution is a promise case (each of the 10 unnamed-read
  forms must be seen to run twice; each keep/rerun case needs its runs), so no execution is redundant. The
  fixed sleeps total 0.6 + 6×0.8 (in 2 waves of 3) + 3 s deadline case + 0.03 s, about 6 s of the budget,
  and each one is the subject of a promise (a lock wait, a parallel bound, a deadline). The 12 s budget is a
  record for `./publish` ordering, and the overrun under load is not waste in the file. Polish.
- **Temp-dir growth: none.** `main` makes one `mkdtemp` top and removes it in `finally`; `fresh_store` and every
  fixture write under that top. Measured: 3,365 entries in `$TMPDIR` before a full run and 3,360 after (other
  workers' files moved); no `selftest_check_once_*` folder left. `RM_RUN_TMP_ROOT` is saved and restored;
  `RM_UNDER_SELFTEST` is set for the process only.
- **Live-state writes: none.** Every store passed to `run_many` is a `fresh_store()` under the temp top; the
  ticks test only reads `list_effect.py` and `list_dispatch.py` source text.
- **Dead code, two deciders, retired requirement: none found.** All 8 `t_` functions are run by `main`, and each
  maps to a promise named in its docstring or the page; helpers `put`, `fake`, `runs`, `fresh_store` and `chk`
  are all used. The `COUNTER` line writes a constant `0` third field that no reader uses (1 field, polish).
- **Source-text pin, polish.** `t_the_ticks_run_their_checks_through_one_batch` asserts on substrings of
  `list_effect.py` and `list_dispatch.py`. It guards a named harm (the ticks running checks one by one) and
  was green here; a rename would make it red on correct code, but no such failure was seen.

## Tests

No code changed, so before and after are the same runs:
`python3 src/RimMandrake/rimflow/selftest_check_once.py` → `PASS: 0 failed`, rc 0, 72 `ok` lines (three runs).

## NOT READ

The module under test (`check_once.py`), `check_reads_hook/sitecustomize.py`, `list_effect.py`,
`list_dispatch.py` and `list_shape.py` were not read; they have their own queue entries. The `/proc read` case
ran on macOS, where `/proc/version` does not exist; it passed on the `open` audit mark, but its Linux behaviour
was not exercised here (COULD NOT LOOK from the Mac). Run time under `./publish` on the Linux seats was not
measured (COULD NOT LOOK from the Mac).
