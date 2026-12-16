# Whole waste read: selftest_list_shape.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 196.
Read all 786 lines (47,549 bytes) at origin/main `da1d17a6eabf7fc53718ff54dfb351d851afa03f` on
2026-12-16, by detached waste worker w1 on the Work Desktop (macOS). Source SHA256 before the repair:
`e80de8600ae2d8155b1af5457cc6c4a60556f8daf1c7c8ac8385418e4e306373`; after the repair (820 lines):
`e5da0c515cba4fbfdeceb0d0ef0184551520396dabc69291e9f4833f29a6d8f7`.

## Before the read

The file existed at origin/main; its newest commit was `b55860318a1ebec9f0ae9858807671b52e99f775`.
The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:591`, 2026-12-02,
before the rule date. No report under `reads/` covered this file (the `list_shape.py` report only runs it).
The file is not flagged.

## Callers

No timer chain (queue.json: `timer_chain: []`). Its recurring callers are a landing and a loop:

- `./publish`, through `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_list_shape.py.json`, when a change
  touches its declared inputs (`design/specs/2026-11-23-list-shape/boundary.md`, `src/RimMandrake/rimflow/roles/list_shape.md`).
  The record declares `"seconds": 3`.
- `src/RimMandrake/rimflow/acceptance/list_shape_mutants.py`, which runs this selftest once for the control and once for
  each of its 35 mutants: 36 runs per mutant pass.

## Measured finding

- **Each `gather()` read another machine and the live repo's history, wasteful, fixed.** Five calls of
  `list_dispatch.gather()` (lines 321, 350, 555, 609, 615 of the old file) ran the full host and readiness reads:
  `host_facts` starts five `ssh mandrake@stevedesktop-wsl` processes per call (`run_host.live_units`, `pool_room`,
  `run_host.read_account`, `host_load`, `run_host.host_gate`), and `readiness_texts` runs `git status` and `git log`
  on the live repo's Pyrelands readiness lists. No assertion in the file reads a host's room or a readiness list.
  Measured by wrapping `subprocess.run` in one run: 25 ssh starts, 5 `git log`, 5 `git status`; the five `gather()`
  calls took 3.76 s of an 11.8 s run. With SteveDesktop reachable one `ssh … true` took 0.45 s; with it unreachable
  each start can wait up to its `ConnectTimeout=10`. The test also read another machine's state from an offline
  selftest, so its result could move with SteveDesktop.
  Repair: a local `gather(st)` helper replaces `host_facts` with `list_dispatch.host_facts_unread` (the shape the
  lane already uses when it reads no host) and `readiness_texts` with `{}`, for the call only, and restores both.
  New check `t_the_test_reads_no_other_machine` counts every ssh and `git log` start of the run. Planted fault
  (the two stubs removed): `FAIL the run started no ssh and no git log of the live repo (30: …)`, 1 FAIL. Repaired:
  ALL PASS, 0 starts.
  Wall time, same machine, alternating runs: old 17.61 s and 17.05 s; new 8.69 s and 9.95 s. Peak RSS by
  `/usr/bin/time -l`: 225 MB before, 56 MB after. Per mutant pass (36 runs) that is about 4.5 minutes saved
  `[guess ~70%: from the two-run mean only]`.

The item rows that the tests read are unchanged: every one of the 152 old `ok` lines still passes, plus the new one.

## Tests before and after

- Before: `python3 src/RimMandrake/rimflow/selftest_list_shape.py`: ALL PASS, 152 ok lines, rc 0.
- After: ALL PASS, 153 ok lines, rc 0.
- `python3 src/RimMandrake/rimflow/acceptance/list_shape_mutants.py` on the repaired file: control green, 25 of 35
  mutants caught, rc 1, 8 min 6 s. All 10 misses read `NOT APPLIED … its anchor … is absent` (9 in `list_dispatch.py`,
  1 in `roles/list_shape.md`): the mutants' anchor strings no longer match those files, which this change did not touch.
  This is pre-existing rot of the mutant file, not a miss of this selftest. Listed, not fixed: the anchors live in
  another file (`acceptance/list_shape_mutants.py`) and re-anchoring 10 mutants changes what that check reads.

## Other categories

- Growth with no bound: none. The test writes only a temporary folder, removed in `main()`'s `finally`.
  `RM_LIST_DISPATCH_DIR` (line 31) is a `mkdtemp` folder that is never removed: polish (a leaked temporary folder,
  `code_review.md` §selftest hygiene); not fixed.
- Dead code: none found. Every `t_` function is in `main()`'s list; `holds_cli`, `world`, `events`, `page`, `part`,
  `lane_it`, `decide` each have callers in the file.
- Two deciders of one fact: none in a test file.
- A requirement that is gone: `shape_grace_h` appears in test configs at lines 365, 388 and 427 although
  `t_each_limit_names_its_danger` proves no code reads it. The key is inert in those dicts; polish, not fixed.

## NOT READ

`list_shape.py`, `list_dispatch.py` and `cli.py` themselves (read only where a stack trace led). The 15 `cli.py file`
and 29 `cli.py shape` subprocess starts (2.9 s and 3.9 s of a run) are the tests' subject, a real CLI round-trip,
and were not judged as waste. Behaviour with SteveDesktop unreachable was not measured (it was reachable).
