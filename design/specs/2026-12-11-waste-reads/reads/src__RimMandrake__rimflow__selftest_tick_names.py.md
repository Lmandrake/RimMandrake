# Whole waste read: selftest_tick_names.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 251.
Read all 287 lines (14,321 bytes) at origin/main `5efca9d3c6112d171290248740990d72f26a9b02` on
2026-12-16 on the Work Desktop (macOS), by detached waste worker w3. Source SHA256:
`b0f85f051eea7aec33b5a7a3e5a45777c6140d34474d40fc077a81572b224eac`.

## Before the read

The source matched origin/main. No `reads/` report covered this file. The only review record is the
flag at `infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:16` (2026-12-03, before the rule
date); the clean records dated 2026-12-05 name the pipeline-test row files, not this source. This read
neither clears the flag nor declares the file CLEAN.

## Recurring caller

No `.timer` or `.service` names this file, and no module imports it (`grep` over `src` and `infrastructure`).
Its recurring caller is the landing door: `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_tick_names.py.json`
gives inputs `design/concepts/*` and the boundary page, so `publish.py::pipeline_checks` runs it as a
subprocess on every landing that touches any file under `design/concepts/` (every mod's design and test
records). That is a landing path, so its waste is significant.

## Measured findings

- **Repeated identical name runs, wasteful, listed (not fixed).** `namers()` loops each kind outside
  `NUMBERED` over all 9 `M.WORDS` stages, but for kinds outside `STAGED` and not `cycle_unfinished` the key
  drops the stage, so the same key is checked up to 9 times. Measured by running `namers` for all 47 mods
  (46 concepts + `LONG_MOD`): 18,518 entries, 13,912 distinct keys, 4,606 duplicates. Over 20 runs each, 0
  duplicate keys gave a different name sequence. Timed with `time.perf_counter` around each entry's 20 runs:
  duplicates cost 4.41 s of 16.53 s (27%) in `t_every_tick_name_is_valid`.
  The smallest fix skips an entry whose key is already in the list. It is not made here: it stops the check
  from feeding `item_name` a stage that no current key distinguishes, so it changes what the check reads
  (the brief's bar for "not small"). The Conductor or a later reader decides.
- **Declared door time is false by 6.7 times, wasteful, listed.** The row declares `"seconds": 3.0`; the whole
  run measured 20.16 s wall, 17.47 s user, 52 MB max RSS (`/usr/bin/time -l`, macOS). Per test (in process):
  `every-tick-name-is-valid` 16.55 s, `a-bad-name-files-with-a-warning` 2.08 s, `only-identity-refuses`
  1.34 s, `namecheck-stays-advisory` 0.46 s, `distinct-work-gets-distinct-names` 0.08 s, import 0.23 s.
  cProfile puts 67 s of the 71 s profiled in `maturation_dispatch.fit_name`/`_fit_one` (3,948,000 `_fit_one`
  calls for 376,000 names): the cost is the names under test, not this file's own code. The `seconds`
  value is not changed here because it feeds the door's time order and budgets (`test_budget.py`). The
  machine that wrote 3.0 is not recorded, and on Linux the time can differ: COULD NOT LOOK there.

## Polish

- **Order-dependent pass, polish.** `t_a_name_refusal_is_no_fault` passes when the file runs as a script
  and FAILS when the module is imported and the test is called in process (decision `launch_failed`, why
  `Unreadable: not initialised: ~/.local/state/rimmandrake/control/control.db does not exist`). The test
  relies on `control.db_path()` seeing a test process from `argv[0]`; `env()` sets `RM_UNDER_SELFTEST` only
  for child CLIs. No caller imports this module, so the door is not affected. The smallest fix sets
  `RM_UNDER_SELFTEST=1` in the parent process at import. Not made: no caller pays for it.

## Other categories

No dead code: each of the 9 `t_` functions is in `main()` and named on the boundary page. No duplicate
decider: `problems()` adds two checks beside `model.mint_problems` (slot 1 and the word minimum) as a test's
oracle, not a second decider on a live path. No stale requirement: `NAMED_KINDS` reads from the source
(15 kinds now). No growth: the scratch ledger is a `tempfile.mkdtemp` folder removed in `main()`'s `finally`.

## Tests

Before and after (no code changed): `python3 src/RimMandrake/rimflow/selftest_tick_names.py` printed
9 PASS, `0 failed`, exit 0.

## NOT READ

The callees' own waste (`maturation_dispatch.fit_name`, `maturation_autonomy.item_name`, `cli.py`) is
outside this file's read. The door's run on Linux and how often a `design/concepts/*` landing happens per
day were not measured.
