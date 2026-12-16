# Whole waste read: selftest_close_repaired_in_run.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 210.
Read all 601 lines (31,509 bytes) at origin/main `9b2e983557d5e0ef64e8cea76699991625e6a7aa` on
2026-12-16, by the detached waste worker w3 on the Work Desktop (macOS). Source SHA256:
`3fa84ef44933b2f9557b6b67be9dea93f5be4b8e0d5ba643b119f3d210e79769`. The newest source commit is
`a6867eef1ccaaa5653950ee09b0bd0ed73bf27ea`.

## Before the read

The file exists. The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`,
2026-12-05 (cleanCount 2), which is before the 2026-12-11 rule date. No reads/ report covered the file, so the read was owed.

## Recurring caller

The file is a selftest of `design/specs/2026-12-01-close-repaired-in-run/boundary.md`. It is not imported, and no
`.timer` or `.service` file names it. Its recurring callers are the landing (`./publish`, through
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_close_repaired_in_run.py.json`, which declares
5 inputs and budgets 5 s) and the nightly/door test sets that are listed in
`design/specs/2026-12-11-tests-earn-their-place/inputs/`. It runs at a landing only when one of its 5 declared inputs changes.

## Measurements (macOS, this clone)

- Whole run: `/usr/bin/time -l` gave 0.57 s real, 0.16 s user, 50.7 MB max RSS, rc 0, 63 `ok` lines, PASS.
  `tests.tsv` row 321 measured 0.59 s on 2026-12-11. The run is 11% of its 5 s budget.
- Subprocess starts: a Popen counter gave 2, both `git -C <tempdir>/repo rev-...`. Both come from `list_effect.tick`
  in the code under test, one for each of the 2 tick calls, so neither is the test's own work.
- File opens: 37 in total. The most-opened file is `src/RimMandrake/rimflow/fixtures/settings/rimflow/list_dispatch.json`
  at 10 opens. The opens come from `list_dispatch`'s settings load during `decide`/`gather`/`brief_text`, not from
  this file. That is a matter for `list_dispatch.py`'s own read, which is FLAGGED. At 10 opens of a small fixture
  in 0.57 s, it is not significant here.
- Import cost: `python3 -X importtime` showed `unittest.mock` at 107 ms cumulative and `list_dispatch` at 93 ms cumulative.
  `unittest.mock` is required by the 16 patched `decide` calls and the `gather` case.

## Findings

- **Wasteful work: none significant.** There are 16 `run_decide` calls, each a pure `decide` on one item. One tempdir
  ledger holds 3 events, and `tick` runs 2 times. No store is read twice by the test itself, and no loop recomputes a
  constant. One run costs 0.57 s at landing pace, so a change would save nothing measurable.
- **Growth with no bound: none.** All writes go to `tempfile.TemporaryDirectory`. A search found no append outside it.
- **Dead code: polish, listed.** `make_state` takes `effect=` and `events=` parameters, but a grep of the 13 call
  sites found none that pass either. The defaults are still read into `fp`, so the parameters are not unreachable
  behaviour. This is polish only, and it was not changed. The `CFG` keys `max_live`, `max_runs_per_item`,
  `max_never_started`, `max_chain_depth`, `opus_cap_usd` and `seat` are all read by `list_dispatch.py` (grep counts 15/5/3/6/2/3).
  `sonnet_cap_usd` has 0 literal hits in list_dispatch.py, but the code reads it as `"%s_cap_usd" % model`
  (list_dispatch.py:2955), so it is live.
- **Two deciders of one fact: none.** The test computes no fact itself. It asserts on `LD.decide`, `LE.tick` and
  `FF.repair_of`, and it repeats no decider logic. `broken_hold` is a planted fault on purpose (mutation check).
- **A requirement that is gone: none found.** The briefs are checked against `finish.py A`, which is the current landing
  command (commit a6867eef1c). The boundary page `design/specs/2026-12-01-close-repaired-in-run/boundary.md` is live.

## Tests

Before: `python3 src/RimMandrake/rimflow/selftest_close_repaired_in_run.py` gave PASS, with 63 ok and 0 FAIL.
No code changed, so there is no after run.

## NOT READ

- The code under test (`list_dispatch.py`, `list_effect.py`, `form_fault.py`, `model.py`) was read only where the
  test calls it. Its own waste reads are separate queue entries.
- Timer-driven execution was not measured, because this file has no timer caller. Linux-only cost (`/proc`, systemd)
  was not looked at: COULD NOT LOOK on macOS, and nothing in the file touches those paths.
- The number of landings per day that touch the 5 declared inputs was not measured.
