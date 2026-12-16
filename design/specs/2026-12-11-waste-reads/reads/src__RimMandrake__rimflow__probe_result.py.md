# Whole waste read: probe_result.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 178.
Read all 105 lines (3,523 bytes) at origin/main `7760becd5a8992fbafb650e76c16424a90c04ec9` on
2026-12-16, by detached waste worker w9 on the Work Desktop. Source SHA256:
`98b6f3ad5da78e3ec88eaa384a8ba11bef594d712e63ded3ec09b9485eea89b4`.

## Before the read

The source's only commit is `0c6b1d6326` (2026-11-19). The only clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`, dated 2026-11-19, which is before the
2026-12-11 rule date; no reads/ report covered the file. So this read was owed.

## Callers

The module is the four-answer result type (`value`, `empty`, `could_not_look`, `failed`) of
`design/specs/2026-11-19-probe-result/boundary.md`. It holds no state, opens no file, starts no
subprocess and reads no store. 32 non-test source files import it (counted with
`grep -rlE 'import probe_result|from probe_result|probe_result as' --include=*.py src`), among them
timer- and launch-path modules (`detached_helper.py`, `work_router.py`, `control.py`, `maturation.py`,
`list_dispatch.py`, `account_live.py`). No systemd unit names it directly; it is paid only as an import
and as object construction inside those callers.

## Measured findings

- **Wasteful work: none.** Import costs 1.6 ms self time (`python3 -X importtime`, one cold run on the
  Desktop). `value(5)` costs 0.11 µs and `len(answer)` 0.07 µs per call (`timeit`, 200,000 calls each).
  Each looked-answer dunder makes one `.value` property read and one `ok` membership test on a 2-tuple;
  there is no loop, no repeated read and no copy. Nothing to reduce.
- **Growth with no bound: none.** The module writes nothing.
- **Dead code: none.** Every public name has a caller or a page promise: `KINDS` is re-exported by
  `monitor_read.py:26` and asserted by `selftest_probe_result.py:116`; `NotAnswered` is caught in
  `selftest_monitor_read.py:198` and `selftest_probe_result.py`; `__float__` and `__index__` are named
  by the page's promise `looked-answers-read-plainly` / the blind-use list and tested at
  `selftest_probe_result.py:66`; `_SAID` serves `__str__`.
- **Two deciders of one fact: none found.** `ok` is the single decider of looked-vs-blind inside the
  module; `_blind` is the single cause check for both blind constructors.
- **A requirement that is gone: none.** The owner's 2026-11-17 four-answer ruling quoted in the
  docstring stands (it is the global rule `distinguish-nothing-from-zero`).

## Tests

No code changed. Before (and only) run on unchanged origin/main:
`python3 src/RimMandrake/rimflow/selftest_probe_result.py` rc=0 `PASS selftest_probe_result`;
`RM_UNDER_SELFTEST=1 python3 src/RimMandrake/rimflow/acceptance/probe_result_promise_breaks_accept.py`
rc=0 `7 of 7 breaks rejected by their named test`.

## NOT READ

Whether callers misuse the type (for example reading `._v` or `str()` of a blind answer as data) was not
read; that belongs to each caller's own read and to `could_not_look_lint.py`. Construction counts per
timer firing in the callers were not measured; at 0.11 µs per answer they cannot be significant unless a
caller builds millions per firing, which no caller was shown to do (COULD NOT LOOK at live firing counts
on this Mac: no systemd).
