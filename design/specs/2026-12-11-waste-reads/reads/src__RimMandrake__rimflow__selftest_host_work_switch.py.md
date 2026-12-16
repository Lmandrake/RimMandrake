# Whole waste read: selftest_host_work_switch.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 264.
Read all 229 lines (12,867 bytes) at origin/main `cbda947e940613ef5cac13de430c9ae77b17f456` on 2026-12-16 by detached waste worker w3
(Work Desktop, macOS). Source SHA256: `84a84fb7b66f06bfa16e64803bda1d07f2bd29390ed2a4570d0b28779e12c673`.

## Before the read

The source matched origin/main. The newest review evidence for this file is the flag at
`infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl` dated 2026-12-03 (same SHA256 as read);
no clean record or `reads/` report dated after 2026-12-11 covered it. The flag stays as debt; this read
neither clears it nor declares the file CLEAN. The newest source commit is `9f3ac8ff7d` (2026-12-03).

## Recurring caller

No `.timer` or `.service` names this file (grep of `src/RimMandrake/Utils/systemd` and `infrastructure/`: 0 hits).
It runs only as a pipeline test, selected at `./publish` by
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_host_work_switch.py.json` when a declared input
changes (declared budget 3 s). No other module imports it. It is on a landing path, so a waste finding would be
significant only if it cost measurable landing time.

## Measurements

- Three runs on the Work Desktop: rc=0, `ALL PASS`, 39 PASS lines, 0 FAIL; wall 0.69 s, 0.39 s, 0.93 s
  (user 0.08–0.13 s). Inside the declared 3 s budget.
- `python3 -X importtime`: the costliest import is `list_dispatch` at 195 ms cumulative (its own import chain,
  not this file's). The one subprocess (`-I` clean-interpreter load) is bounded by `time_budget.CALL_S`.
- The temp directory is removed in `finally` and the three env vars are restored: no disk growth per run.

## Findings

- **Undeclared exercised modules, listed (not fixed).** The test exercises `mod_work.py`
  (`t_mod_work_not_sent_to_a_switched_host`), `Utils/testq/pipeline_admit.py`, `mod_owner_hold.py` and
  `incident.py` (`t_loads_by_path_from_a_clean_interpreter`), but its pipeline_tests.d record declares none of
  these four (count: 4 of 9 exercised source files undeclared). A change to them alone does not re-select this test
  at `./publish`; the by-path check guards a measured 2026-11-30 outage (`239b01ff28`). This changes what the
  selection reads, so by the brief it is not a small fix: reported for the owner of the test-selection records.
- Wasteful work: none measured (sub-second run, no repeated reads met the evidence bar).
- Growth with no bound: none (temp dir removed every run).
- Dead code: none; every helper and test function is called from `main`.
- Two deciders of one fact / gone requirement: none found; the switch, age filter and switch-refusal checks each
  exercise the one decider in their module.

## Tests before and after

No code changed. Before = after: `python3 src/RimMandrake/rimflow/selftest_host_work_switch.py` rc=0, ALL PASS.

## NOT READ

The modules under test (`host_work_switch.py`, `work_bundle.py`, `list_dispatch.py`, `maturation_now.py`,
`mod_work.py`, `pipeline_admit.py`) were not read whole; their own queue entries own them. Landing-path cadence
(how often `./publish` selects this test per day): COULD NOT LOOK, not measured here.
