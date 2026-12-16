# Whole waste read: selftest_live_kinds.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 197.
Read all 825 lines (46,621 bytes) at origin/main `74ef0204a1f1bcd8497f06cb4c170dec994f0413` on 2026-12-16
by detached waste worker w6 on the Work Desktop (macOS). Source SHA256 read:
`a5d273a92f56308045feb2c743f9b5bc0872d66ee4586fa74d8ea488322189b2`.

## Before the read

The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3794`, 2026-12-08, with the
same SHA256 as the source read: the file had not changed since, and that record predates the 2026-12-11 rule date,
so this read was owed. The only flag (2026-12-03) was unflagged on 2026-12-05 (`flags/BENCH.jsonl`). No reads/ report
covered this file; `reads/src__RimMandrake__rimflow__live_kinds.py.md` reads the module under test, not this file.

## Callers

No timer chain (queue.json: `timer_chain: []`). The recurring caller is the landing: `./publish` runs it through
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_live_kinds.py.json` whenever
`boundary.md`, `designer_scene_contract.md` or `testq.py` changes, and it is in the nightly and door test lists
(`design/specs/2026-12-11-tests-earn-their-place/inputs/`). `selftest_accept_x_of_y_mark.py` and
`selftest_raid_pause.py` import its helpers (not `run` or `missed_mutants`). A landing path, so waste here counts.

## Measured findings

- **Planted-fault phase runs the costliest test first, wasteful, fixed.** `main` runs the 30 tests once green, then
  for each of 27 planted faults re-runs the list in source order until the first red. Measured on unchanged
  origin/main: one green pass 12.8 s, of which `t_old_rows_read_as_today` (first in the list)
  took 8.3 s; the 27 plants took 252.7 s together (6.4–14.7 s each, 470–653 temp visits built each),
  because every plant first paid the 8.3 s test, which was the first red for only 2 of the 27. The fix records each
  test's seconds in the green pass and runs the plants over the tests sorted cheapest first. A plant still stops at
  its first red, and each plant is still put back; which plants are caught does not change (all 27 before and
  after), nor any test's assertion. Whole file under `/usr/bin/time -l`, load average about 17:
  before 346.1 s wall, 15.0 s user, 86.8 s sys, 76 MB peak RSS; after 53.3 s wall, 3.1 s user, 14.8 s sys, 64 MB.
  CPU per run 101.8 s → 17.8 s. New test `t_plants_run_cheapest_tests_first` failed on the old code
  (`TypeError: missed_mutants() got an unexpected keyword argument 'seconds'`) and passes on the new.
- **Unused parameter, dead, polish.** `called(call, rows=None, ...)` never reads `rows`; its four call sites
  (lines 507, 560, 569, 580 at the read sha) never pass it. A selftest helper; not worth a touch.
- **Recorded seconds stale, listed.** The pipeline_tests entry says `"seconds": 27`; this machine measured 346 s
  before and 53 s after under heavy load. The entry is another component's record; not changed here.

## Tests before and after

Before (unchanged origin/main): `python3 src/RimMandrake/rimflow/selftest_live_kinds.py` →
`PASS selftest_live_kinds: 30 tests; every planted fault caught (27)`, rc 0.
After: `PASS selftest_live_kinds: 31 tests; every planted fault caught (27)`, rc 0.
Importers after: `selftest_accept_x_of_y_mark.py` rc 0, `selftest_raid_pause.py` rc 0 (15 of 15).

## Other categories and unknowns

No unbounded growth: every file is in temp roots, removed at the end (`S.TMP`, per-test `mkdtemp` with
`rmtree`); `own_world`'s temp directory from `selftest_maturation` is not removed by this file (one small
temp tree per run; size not measured: COULD NOT LOOK at what macOS cleans). No duplicate decider or stale
requirement met the evidence bar; all 27 plants still map to live attributes of `live_kinds`, `shortfall` and
`maturation` (each `getattr` succeeded in the run). The 654 temp visits of the green pass were not reduced:
each builds a distinct reading, and sharing them would change what a test reads. Why sys time dominates
(87 s of 102 s CPU) was not profiled: NOT READ. Linux timings (the seat host) were not measured.
