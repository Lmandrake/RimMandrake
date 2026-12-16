# Whole waste read: check_reads_hook/sitecustomize.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 148.
Read all 179 lines (8,100 bytes) at origin/main `ae0eb872ed4663435632445ddecf563c2cccba14` on
2026-12-16, on the Work Desktop (macOS), by detached waste worker w5. Source SHA256:
`e9abd89d778dcf223e4e2653a46bd6a6f62574ef289117bca904094b641749ca`.

## Before the read

The source matched origin/main; its newest commit is `603ad47c90` (2026-12-02). No clean record exists for this
path; the only review record is the flag `infrastructure/state/code_review/flags/BENCH.jsonl:101` (2026-11-28, the
.pyc-source fix, landed as `ea7cc31113`). No reads/ report covered this file, so this read was owed. This read does
not clear the flag and does not declare the file CLEAN.

## Recurring caller

`check_once.run_one` (`check_once.py:316-319`) puts `check_reads_hook/` first on `PYTHONPATH` and sets
`RM_CHECK_READS` for every named `cmd:` outcome check it runs. Python imports this file at the start of each Python
process of that check, children included. The callers of `check_once` are `list_effect.py tick` (timer
`rm-list-effect`, every 10 min) and `list_dispatch.py tick` (timer `rm-list-dispatch`, every 15 min), plus
`list_shape.py`: a timer/loop path. The queue's static chain through `rm-clone-return.timer` → `publish.py` →
`door_reads.py` names a may-run path; that chain was not followed further. With the hook unset
(`RM_CHECK_READS` empty), `_install` returns at once and only `_chain` runs.

## Measurements (this machine, load average 34-43 from other workers)

- **One real lane check.** `python3 src/RimMandrake/rimflow/list_shape.py holds ABYSS_CRAGS_ART_ON_PORTED_DEFS_1`,
  three paired runs: 1.58 / 1.27 / 1.72 s hooked against 1.52 / 1.49 / 1.34 s unhooked (and 1.37 / 1.47 against
  1.67 / 1.94 earlier). The differences are inside run-to-run noise. Under `cProfile` the hook's `note`/`inner`/`sig`
  together took 3 ms of 3,746 ms. The process raised 357 audit events (93 `open`, 92 `import`); the record held
  131 reads, 0 `why`, 0 kids.
- **Per audit event.** A non-matching event costs 0.03 µs in `hook` (200,000 `sys.audit` calls).
- **Per wrapped call.** 20,000 `os.stat` of one repeated relative path: 1.0 / 1.2 µs unhooked against 60.6 / 39.6 µs
  hooked; with an absolute path 2.2 µs hooked. `cProfile` puts 126 of 151 ms (5,000 calls) in `os.getcwd`, which
  `note` calls before its `p in reads` early return for every relative path. A counting wrapper over the real check
  above found 3 `getcwd` calls in the whole process, so this is about 0.1 ms per check: not significant.
  `getcwd` is slow on this macOS volume; its cost on the Linux timer hosts is UNMEASURED.
- **Process start.** Median of 40 `python3 -c pass` starts: 23.5 / 38.5 ms hook off against 31.8 / 43.8 ms hook on.
  `-X importtime` puts the file at 11.3 ms cumulative, almost all `json` (5.0-6.0 ms, including `re`) and
  `hashlib` (3.2-3.7 ms). A real check imports `json`, `re` and `hashlib` itself (`list_shape.py` import times
  1.3, 3.9 and 3.4 ms), so the hook pays them in advance rather than adding them. Not a finding.
- **Growth.** `reads` and `why` live for one process; the record writes `why[:20]`. Each record folder is a
  `mkdtemp` that `check_once.run_one` removes in a `finally`. No unbounded growth.

## Findings

- No wasteful work met the evidence bar on the timer path (measurements above).
- **`getcwd` before the duplicate test, listed (polish).** `note` (`sitecustomize.py:63-64`) joins a relative path
  with `os.getcwd()` before it checks `p in reads`; a process that stats one relative path in a loop pays about
  25-50 µs a call on this Mac. The real lane check made 3 such calls. Test 1 (worth the touch) does not pass.
- **Two copies of `sig`, listed (polish, by design).** `sitecustomize.sig` and `check_once.sig` compute the same key;
  the hook cannot import `check_once` (it would load the check's own modules into every hooked process). The selftest
  `t_the_hook_and_the_beat_key_a_path_alike` keeps the two in agreement, so this is not an unguarded double decider.
- No dead code: each branch of `hook` maps to an event the docstring names; `_chain` is reached on every start.
- No retired requirement: the record fields (`pid`, `ppid`, `clause`, `argv`, `kids`, `why`, `reads`) are the ones
  `check_once.collect` reads (page `design/specs/2026-11-27-check-once/boundary.md`).

## Tests

`python3 src/RimMandrake/rimflow/selftest_check_once.py`: `PASS: 0 failed`, rc 0, 8.3 s. No code changed, so no
after run and no fresh read is owed.

## NOT READ / COULD NOT LOOK

- The Linux timer hosts (where `rm-list-effect` and `rm-list-dispatch` run) were not reached: per-call `getcwd` cost
  and fleet-wide hooked-check cost there are UNMEASURED; one check on one machine was measured.
- The `/proc` branch of `note` and Linux-only audit paths were not exercised on this machine: COULD NOT LOOK.
- `check_once.py` was read only where it meets this file; it has its own queue entry.
