# Whole waste read: failure_class.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 137.
Read all 196 lines (9,659 bytes) at origin/main `ddfe4dec2de89bacf90ecf8d309f313991bbfa08` on
2026-12-16 by detached waste worker w4 on the Work Desktop (macOS). Source SHA256:
`0edb420e5d0689cbd9785ae069ca69731da93be1b5727b3a34560ce1800f1d0a`.

## Before the read

The file exists. The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1251`,
2026-12-03 (before the 2026-12-11 rule date), so this read was still owed. The later flag at
`infrastructure/state/code_review/flags/OPERATIONS.jsonl:9` (2026-12-10, "Git ref-lock failures read as
APPARATUS FAULT and spend no retry") is on the same source hash; it remains debt, and this waste read neither
clears the flag nor declares the component CLEAN. No `reads/` report covered the file. The source's newest
commit is `f7401b8d87`.

## Recurring caller

Queue timer chain: `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` → `cli.py` →
`failure_class.py`. Other importers (static grep, 21 files) include `list_dispatch.py`, `red_dispatch.py`,
`work_bundle.py`, `quiet_scan.py`, `form_fault.py`, `maturation_now.py`, `testq/ingest.py`,
`testq/steward.py`, `artpipe/requeue_flakes.py` and `tick_sweep.py`. Enabled timers and executed branches
were not measured (macOS: no systemd here): COULD NOT LOOK.

## Findings by the five categories

- **Wasteful work: none significant.** The module is pure: no file is written, and none is read except through
  `run_void.system_cause` (one `waiting_starts.freeze_cause` state read for a finished, non-success run).
  Measured here: `of_run` 4.2 µs per call over 6,000 calls on three record shapes; `of_testq` on the INVALID
  path that loads `invalid_class` 3.7 µs per call over 2,000 calls. The `testq` directory was added to
  `sys.path` exactly once over those 2,000 calls (guarded append), so no path growth.
- **Growth with no bound: none.** No module-level cache, list or store; `count` builds one Counter per call.
- **Dead code: none.** Direct external call sites (static grep, selftests excluded): `read` 10, `of_run` 7,
  `count` 5, `of_launch` 2, `of_row`, `of_testq`, `of_error`, `of_artpipe`, `named` 1 each. `of_stop` has 0
  external call sites but is reached from `of_run` when a stop order is passed (`red_dispatch.py:219`,
  `work_bundle.py:1745`). `FC.SYSTEM` and `FC.UNCLASSED` are read outside the module.
- **Two deciders of one fact: none.** `of_run` delegates the system-cause decision to `run_void.system_cause`
  and adds only the word mapping; it does not re-decide it.
- **A requirement that is gone: none found.** The `host_end` branch serves the live SteveDesktop remote runs
  (promise a-remote-run-reads-its-hosts-end).

No fix was made.

## Tests

`python3 src/RimMandrake/rimflow/selftest_failure_class.py`: `8 tests, 13 mutants, OK` (rc 0). No code changed,
so no after-run is owed.

## NOT READ

`run_void.py`, `live_kinds.py` and `testq/invalid_class.py` were read only where this module calls them. Live
call frequency per timer firing and daily call counts: NOT READ (needs the Linux hosts' journals); at the
measured per-call cost no daily figure would make a finding significant, but no daily figure is claimed.
