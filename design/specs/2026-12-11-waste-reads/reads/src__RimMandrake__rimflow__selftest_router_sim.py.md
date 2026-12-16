# Whole waste read: selftest_router_sim.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 269.
Read all 271 lines (12,139 bytes) at origin/main `171b2d529b848db1f6ab9ef39624f2ecae2be3b5` on
2026-12-16 by detached waste worker w5 on the Work Desktop. Source SHA256 before:
`edfb5c3d2c62e4cf4cc979c84a4645f359a1d707b41d6d0ccf6eb1ba3e6f05a0`; after the fix (289 lines):
`8e49e5eaea69818056893f0d12e216869855f6c10338da8eb01fecc6fea47944`.

## Before the read

The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:4133` (2026-12-10),
before the rule date. No `reads/` report covered this file. The source's newest commit was `682d1c4455` (2026-12-10).

## Callers

The queue records no timer chain; no `.timer` or `.service` file names it. The recurring caller is the landing:
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_router_sim.py.json` runs this file at `./publish`
whenever any of 15 input globs change (`*router*.py`, `control.py`, `list_dispatch.py`, `account_*.py` and others);
the `router_sim.py` read counts 160 commits to those inputs since 2026-12-09. That row declares `"seconds": 15`,
but the measured run is 30–44 s on this Mac (below). No other code imports it; `selftest_tests_read_no_live_settings.py`
names it only in a docstring.

## Measured findings

- **Duplicate adversarial scenarios replayed, wasteful, fixed.** `t_adversarial_events_are_reproducible` built
  842 scenarios (330 permutation pairs x 3 pickup positions + 512 seeded draws), but only 792 are distinct
  [measured, `json.dumps(events, sort_keys=True)` set size]. Each scenario is replayed twice (once to check, once to
  prove the trace reproduces), so 100 of 1,684 Simulations repeated work already checked: 5.9% of the test.
  The scenario list now drops an exact repeat (first occurrence kept, pairs before seeds, order unchanged), in a new
  `adversarial_scenarios()`; the test now builds 1,584 Simulations [measured, counter around
  `Simulation.__init__`]. The set of distinct checked scenarios and every assertion are the same, so the check reads
  the same inputs. New test `t_adversarial_scenarios_are_distinct` pins 792 distinct scenarios; on the old file it
  fails (no deduplicated list: 842 drawn, 50 repeats) and passes on the new one.
- **Outside this file, pointer only.** Per-Simulation `list_dispatch.load_cfg()` store reads dominate the
  adversarial test's cost (43.0 s of 45.2 s in the per-test timing here, 1,684 Simulations). That finding and its
  smallest fix are already listed in the `router_sim.py` report and belong to `router_sim.py`.
- **Declared test seconds stale, polish, listed.** The pipeline_tests row says 15 s; four measured runs took
  32.2–44.1 s wall. Not changed: the row is not this file, and whether the number budgets anything was not read.

## No further findings

Growth with no bound: none; the selftest writes no file or store. Dead code: none found; every `t_` function is in
`main()`. Duplicate decider: none; `cases()` is read 5 times per run at 0.27 ms each [measured], polish. Stale
requirement: none found.

## Tests

`RM_UNDER_SELFTEST=1 python3 src/RimMandrake/rimflow/selftest_router_sim.py` (without the variable, a direct import
fails on the missing live control store, as designed):
- before, unchanged origin/main: 9 tests OK, 44.13 s and 40.87 s real, 54.3 MB peak RSS (`/usr/bin/time -l`);
- after: 10 tests OK, 39.35 s and 32.20 s real, 55.2 MB peak RSS. The adversarial test alone took 29.8 s and 35.7 s
  after. The runs are noisy (±6 s between identical runs), so the wall-clock saving is within noise; the measured
  saving is the 100 fewer Simulations (5.9% of the test's replays).

## NOT READ

`router_sim.py`, `router_sim_cases.json`, `router_sim_dec1.json` and `tripped_us.md` were read only as they bear on
this file. No `./publish` log was timed; the landing cost is inferred from local runs on this Mac.
