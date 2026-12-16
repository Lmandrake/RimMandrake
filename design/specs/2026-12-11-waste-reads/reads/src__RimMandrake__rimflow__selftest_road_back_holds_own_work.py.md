# Whole waste read: selftest_road_back_holds_own_work.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 282.
Read all 191 lines (10,174 bytes) at origin/main `20d0a666137bf3390a95dc716fc6471e8d08e46a` on
2026-12-16 by detached waste worker w11 on the Work Desktop. Source SHA256:
`acd82e46af09dd46fa6a92d5203e27149f232554423bcada1dddb3e215b2baad`.

## Before the read

The source matched origin/main. The older clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1255` (2026-12-02). The later flag at
`infrastructure/state/code_review/flags/OPERATIONS.jsonl:10` (2026-12-11, empty `--only` reported PASS)
names the same source SHA256; the queue rules say a flag alone does not settle this read. That flag's
fix is present: `--only` with no names exits 2 [measured]. No `reads/` report covered this file.
The newest source commit is `42e2debe9a`.

## Callers

No timer chain (`queue.json` position 282: `timer_chain: []`). The file is a pipeline test whose
declared inputs (`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_road_back_holds_own_work.py.json`)
are the boundary page, `maturation.py`, `maturation_autonomy.py` and `maturation_dispatch.py`; it runs at
`./publish` when one of those changes. The recorded door history
(`design/specs/2026-12-11-tests-earn-their-place/inputs/door_tests.json`) shows 152 door runs and 0 failures;
the nightly record shows 7 runs and 0 failures. No module imports it.

## Measurements and findings

- **Wall clock and work per run, no finding.** Four runs on this Mac: 0.60, 0.68, 0.91 and 0.14 s real,
  0.08 s user, all 15 checks ok [measured]. `-X importtime` puts the largest cost in importing
  `maturation` (72.8 ms cumulative); the tests themselves write seven one-shard temp ledgers. The cost is the
  import of the modules under test, which the test must load; nothing to remove.
- **Disk growth, no finding.** Temp roots are made inside one `mkdtemp` and removed in `main`'s `finally`.
  Zero `rb_own_work_*` directories remained in `$TMPDIR` after five runs [measured]. The four sites made by
  the home loop in case 1 are not removed one by one but go with that root; bounded by four per run.
- **Duplicate decider, dead code, retired requirement: none.** Each of the three tests maps to one promise of
  `design/specs/2026-11-27-road-back-holds-own-work/boundary.md`; each `MN.gather` stub is restored in a
  `finally`. The `boom` stub in case 3 lacks the `tick` keyword that other stubs take, but
  `live_units_on` calls `gather(root, live=True)` only, so the stub is reached as written [read, not a fault].
- **Polish, listed, not fixed:** none worth the touch.

No significant finding (none on a timer, landing loop or launch path beyond the publish-time run measured
above). No code changed.

## Tests

`python3 src/RimMandrake/rimflow/selftest_road_back_holds_own_work.py`: PASS, 0 failing checks, before
(and no after: nothing changed).

## NOT READ

The modules under test (`maturation.py`, `maturation_autonomy.py`, `maturation_dispatch.py`) were read only at
`live_units_on`; their own waste reads are separate queue entries. The rate at which their changes trigger this
test at `./publish` was not measured beyond the recorded 152 door runs.
