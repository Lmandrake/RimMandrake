# Whole waste read: selftest_list_home.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 233.
Read all 336 lines (18,462 bytes) at origin/main `a00d8891690291b59be2069e9962ad168f6aa270` on
2026-12-16 on the Work Desktop (macOS), by detached waste worker w10. Source SHA256:
`1133a9b8fc045431eb2c29bc1950b7f6849d5737f79178013c1e15c94215e352`.

## Before the read

The file exists and matches origin/main. The old clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1492` (2026-12-05). No `reads/` report and no clean
record after 2026-12-11 covered the file. The newest commit on the file is
`89936de0dacd0c41292d504bb4e80c9a65731ba9` (2026-12-03).

## Callers

The queue records no timer chain for this file. The callers are:

- `./publish`, through `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_list_home.py.json`
  (budget 30 s; inputs: `design/specs/2026-11-23-old-tickets-by-home/boundary.md`, plus the import closure the door
  computes). This is a landing path, run only when the door selects it.
- `boundary_check.py`, through `src/RimMandrake/Utils/boundary_pages.d/2026-11-23-old-tickets-by-home.boundary.md.json`.
- No Python module imports it (`grep -rn selftest_list_home --include=*.py src`: only docstring/comment mentions in
  `list_home.py` and `selftest_model.py`). No `.timer` or `.service` file names it or `list_home`.

## Findings

- **Wall time: well inside budget; no redundant child process.** Measured: three full runs at load average 13–19
  on this machine took 7.6 s wall (user 3.0 s, sys 1.4 s), against the record's 30 s. One run makes 34
  `subprocess.run` calls of `cli.py`, 10.6 s summed under an instrumented run (calls overlap no other work; the
  sum exceeds wall because instrumented load differed). One `cli.py file` on a throwaway ledger costs 0.17–0.43 s.
  Each call is a promise case: the ledger-write, bad-row (8 refusal forms × one write attempt each, the subject of
  the promise "writes nothing"), rows-file rerun, place and no-other-field cases drive the real CLI path. The
  in-process ledger replays (11, 0.004 s total) and 28 ledger reads cost nothing measurable. No change.
- **Temp-dir growth: none.** `main` makes one `mkdtemp` top and removes it in `finally`. Measured: 0
  `selftest_list_home_*` entries in `$TMPDIR` before and after a full run; `git status --porcelain` empty after.
  Every environment variable it sets (`RIMFLOW_LEDGER`, `RIMFLOW_ITEMS`, `RIMFLOW_GITINDEX`, `RIMFLOW_PROBE`,
  `RM_CONTROL_DB`, `RM_DISPATCHER_STATE`) is saved and restored; `t_could_not_look_is_not_an_empty_list` restores
  `RIMFLOW_LEDGER` and `list_dispatch.load_cfg` in its own `finally`.
- **Live-state writes: none.** Every CLI call runs with the throwaway ledger, items, control db and dispatcher state;
  `place_main` is called with `publish=False`.
- **Dead code, two deciders, retired requirement: none found.** All 11 `t_` functions are run by `main`, and each
  maps one-to-one to the 11 promises of the boundary page (page names in hyphen form). Helpers `chk`, `LH`, `cli`,
  `world`, `events`, `fil`, `rows`, `H`, `_old`, `WORDS`, `BEFORE` are all used. `BEFORE` is used once
  (`t_place_writes_only_rule_homes`). Polish only: `t_a_bad_row_writes_nothing_and_names_the_repair` calls
  `LH().fields(...)` twice in one lambda (16 pure in-process calls, unmeasurable cost).
- **Unbounded growth: none.** The file keeps no state across runs.

## Tests before and after

`python3 src/RimMandrake/rimflow/selftest_list_home.py`: ALL PASS (55 ok lines), rc 0, twice. No code changed.

## NOT READ

`list_home.py`, `cli.py`, `model.py` and `list_dispatch.py` (the code under test) were not read whole; this read
covers the selftest file only. Door selection frequency (how often `./publish` actually selects this test) was not
measured. Linux/Archmagi timing was not measured; the 30 s budget record is from there.
