# Whole waste read: selftest_workshop_intake.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 337.
Read all 119 lines (5,124 bytes) at origin/main `e4dca83c1c4721d6ea5b10de23afafb3476d3843` on
2026-12-16 on the Work Desktop (macOS), by detached waste worker w10. Source SHA256:
`5abfd32e6fefccd46241efbc7725f6c5c8bad1f6776809ee0e8d230c215b80ee`.

Light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: grepped the repo
(py/json/md/xml) for `selftest_workshop_intake` outside this report and the code-review ledger.
Every hit is: `./publish`/nightly via `pipeline_tests.d/tests/rimflow.selftest_workshop_intake.py.json`
and `pipeline_files/.../rimflow.selftest_workshop_intake.py.json` (landing path, not a timer);
`boundary_pages.d/2026-12-01-workshop-intake.boundary.md.json`; design-spec prose and the outside-
reviewer log (history, not callers); two other selftests naming it as a string literal fixture
(`selftest_bundle_route_holds.py` sets `sys.argv[0]` to its path to simulate a selftest process;
`work_bundle.py:744` names it in a docstring describing `route_reader()`'s detection, not an import).
`design/specs/2026-12-11-tests-earn-their-place/inputs/{door_tests,nightly}.json` hold only recorded
run-cost numbers for this file, not a caller. Queue's own `queue.json` position 337 record confirms
`"timer_chain": []`, `"flagged": false`.

## Findings

- No dead code found. All 5 imports (`patch`, `LD`, `LS`, `model`, `WB`) are used. All 4 `t_`
  functions are run by `main`'s tuple. No unused helper, parameter, or constant.
- No repeated work, no growth, no two deciders, no retired requirement found in this file.

## Tests

No code changed, so before and after are the same run: `python3 selftest_workshop_intake.py` →
4/4 `PASS` lines, rc 0.

## NOT READ

The modules under test (`list_dispatch.py`, `list_shape.py`, `work_bundle.py`, `model.py`) were
not read here; they have their own queue entries.
