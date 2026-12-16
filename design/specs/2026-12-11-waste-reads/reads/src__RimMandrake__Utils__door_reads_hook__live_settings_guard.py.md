# Whole waste read: live_settings_guard.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 179.
Read all 71 lines (3,178 bytes) at origin/main `61cd772d74becdbc7874d4c6c59c1486959ab29d` on 2026-12-16
on the Work Desktop (macOS), detached waste worker w6. Source SHA256 read:
`91aa05631faa97361e8c696a3b36c7714deb33cf851f894f2fc5cc08fac09cdc`; after the fix:
`3880dfbc4f749759f2dd925fc74d0ff7f032fe3c23d4a5dac5e7f8c99fae1231`.

## Before the read

The only clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:110`, 2026-11-30, before the
rule date; no `reads/` report covered the file. The source's only commit is `907198bc0d` (2026-11-30). The
outside-reviewer log reads of 2026-12-09 and later read this file beside `settings_source.py` and
`sitecustomize.py`, not as its own whole waste read, so the read was still owed.

## Recurring caller

`door_reads_hook/sitecustomize.py` calls `install()` in every Python process the door starts when
`RM_TEST_LIVE_SETTINGS_REPORT` is set: `door_reads.py:120` sets it, and `publish.py:3596` sets it for whole-tree
`selftest_*.py` checks at every `./publish`. Queue timer chain: `rm-clone-return.timer` → `detached_helper.py` →
`publish.py` → `door_reads.py` → `sitecustomize.py` → this file. So the audit hook runs on every `open` in every
test process at every landing: a landing path, significant by the method.

## Measured findings

- **One `os.getcwd()` per unmatched open, wasteful, fixed.** `check()` joined every opened path to
  `cwd or os.getcwd()` before its name filter, so every `open` of any file in a guarded test paid a `getcwd`
  system call although nearly every name is no live setting. Measured on the Work Desktop (min of 7 × 5,000 opens
  of one small file, under load): the old guard added 26.7 and 53.1 µs per open (two runs); `os.getcwd()` alone
  measured 31 µs, `islink` 2 µs. After the fix the added cost read −0.9 and −1.1 µs (inside noise).
  `selftest_control_settings.py` makes 13,466 opens in one run (counted with an audit hook), so the old guard cost
  it about 0.36–0.71 s of 88.6 s per landing that runs it [measured per open; per-run figure is the product, not
  timed]. The fix joins only when the subprocess event supplies a `cwd`; a relative name otherwise stays relative,
  and `basename`, `islink` and `realpath` resolve it against the process cwd exactly as the joined path did, so
  the set of refused paths is unchanged. New test `unmatched_open_cost_problems` in
  `src/RimMandrake/Utils/selftest_tests_read_no_live_settings.py` failed on the old code ("called os.getcwd()
  200 times for 200 opens of an unmatched file") and passes on the new.

No dead code, second decider of one fact, growth without bound or gone requirement was found: `install()` builds
its path sets once (import plus install measured 5.5 ms per process); the report file is appended only on a
refusal, which also raises. The `subprocess.Popen` branch saw 45 events in one `selftest_control_settings.py` run
and does work only for nine named programs: not significant.

## Tests before and after

- `selftest_tests_read_no_live_settings.py`: PASS before the new test; the new test FAIL on old code; PASS after
  (all existing refusal probes, including the symlink alias, the `file:` URI connect, the fixture pass-through and
  the module-hygiene probe).
- `selftest_door_reads.py`: GREEN 0 red on old and new code.
- `selftest_door_result_cache.py`: 0 failed on old and new code.

## NOT READ

The guard was not run under a real `./publish` door on Archmagi; the landing-time saving across all checks is
not timed (only per open and the open count of one selftest). `/proc`- and systemd-based measurements were not
needed. `sitecustomize.py`, `door_reads.py` and `settings_source.py` were read only where they meet this file.
