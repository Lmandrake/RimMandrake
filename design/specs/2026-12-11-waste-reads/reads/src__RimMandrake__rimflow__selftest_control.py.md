# Whole waste read: selftest_control.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 188.
Read all 4,174 lines (257,494 bytes) at origin/main `c2772754a94d3fe484fd55afbf2eb7de9746f01e` on
2026-12-16 between about 09:10 and 09:45 PST, on the Work Desktop (macOS). Source SHA256:
`fb4f4f65d4b59d951d0e15a3c18255148a04be8339064d2a49feada760862ce1`. The source's newest commit is
`fbdbc3279424c6c075e9fbb92c9fc87b40d621ca`. The queue recorded 4,037 lines; the file has grown 137 lines since.
origin/main moved to `9a5fac5a89e4e50311341f3953c5a418ff35fce8` during the read; the source is unchanged there.

## Before the read

The file exists on origin/main. No `reads/` report covers it. The newest clean records are
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1472` and `:3213` (both 2026-12-05), and the newest
flag is `infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:47` (2026-12-06). No clean record dated
after 2026-12-11 settles this read. The flag remains debt; this historical waste read neither clears the flag
nor declares the component CLEAN.

## Callers

- `./publish` runs this file when a change touches its inputs (`pipeline_tests.d/tests/rimflow.selftest_control.py.json`,
  budget 40 s). That is the only recurring caller: a landing path.
- The queue records no timer chain (`timer_chain: []`). No `.timer` or `.service` names the file
  (`grep -rn selftest_control src/RimMandrake/Utils/systemd infrastructure/`: no unit hit).
- `main()` takes one machine-wide `flock` (`/tmp/rm-selftest-control-<uid>.lock`) so sibling clones take turns;
  its named danger is the fixed `rm-probe-` unit names in the one user systemd.

## Measurements (macOS, no systemd, no `/proc`)

- Whole run: 63.2 s wall, 10.6 s user, 6.8 s sys, peak RSS 174 MB (`/usr/bin/time -l`); 591 `ok`, 20 FAIL,
  6 UNRUN, rc 1. A second, instrumented run counted 137 child processes: 44 `control.py` CLI calls,
  37 `python -c` children, 26 `mod_owner_hold.py` calls, 11 `systemctl` attempts, 3 `cli.py`, 4 `sleep`.
- Slowest tests (per-test wall, one run): `t_unreadable` 7.7 s, `t_verbs` 7.3 s, `t_review_claims_round_three`
  4.3 s, `t_probe_never_lies` 3.1 s, `t_a_test_process_starts_no_real_unit` 2.9 s, `t_sites` 2.8 s; the other
  65 tests are each under 2.6 s. 71 test functions; all 71 are in `main()`'s list, none is listed twice, and the
  13 promise-name aliases (`t_off_blocks_starts = t_race`, ...) are read by `boundary_check.py` and run once.
- `fresh()` (104 calls): 15.0 ms each, about 1.6 s per run.

## Findings

No finding is significant. Each slow part is a wait that the test's promise needs, or a measurement that
is itself the promise.

- **Locked-store waits, listed (not waste).** `t_unreadable`'s locked case and `t_probe_never_lies`' doctor case
  spend their time in SQLite busy waits: `launch_unit` 3.23 s and `condition` 3.12 s on one locked store
  (measured), and `doctor` about 3 s (`PRAGMA busy_timeout=3000`, `control.py:5017`). The promises
  (unreadable-store-launches-nothing; slice review 17: a write-locked store is never reported healthy) are
  about the lock held past those timeouts, so the wait is the reading. Shortening it would change what the
  check reads; per the brief that is not a small fix. Not changed.
- **Repeated pipe calls in `t_verbs`, listed (not waste).** 31 `pipe` processes (7.3 s of 7.8 s): 5 timed calls
  each for `show`, `why` and `log`, and up to 4 re-timings of a call over 1 s. The p95-under-1-s promise is a
  measurement over a fresh Python per call, and the re-timing guards a named, recorded danger (load-stalled
  calls, 2026-11-19 and 2026-12-06). Not changed.
- **`call_sites()` over the real tree, listed (polish).** `t_sites` scans the real `src/RimMandrake` once
  (2.95 s, 15 sites); the five mutant scans take under 1 ms each. One scan per run; it is the census the promise
  one-admission-point reads. Not changed.
- **`time.sleep` in round three, listed (not waste).** 2.7 s of `t_review_claims_round_three` are the planted lock
  holders (`lock_for(1.0)`, twice) and the planted slow kills (0.3 s), each the race its claim reproduces.
- **Dead code, two deciders, retired requirements: none found.** Every `def` has a caller (a per-name search found
  no helper used only at its definition). The retired relentless tick is checked as absent
  (`t_owner_import`), not served.
- **Growth with no bound: none in this file.** The selftest writes only under its `mkdtemp` folder and removes it
  at exit (`shutil.rmtree(TMP)`). Measured: after each of my runs no `selftest-control-*` folder was left beyond
  the runs killed by my own profiler. 35 `rm-control-selftest-*` folders under `$TMPDIR` (12 from 2026-12-15,
  23 from 2026-12-16) did not grow during this file's runs; `control.py:247` makes them for other test processes
  with no `RM_CONTROL_DB`, so they are outside this read.

## Tests

`python3 src/RimMandrake/rimflow/selftest_control.py` on unchanged origin/main: 20 FAIL, 6 UNRUN, rc 1. Every
failure is a macOS platform fault, pre-existing, also recorded at `infrastructure/agents/outside_reviewer_log.md:89`:
no `systemctl` (the claim r2-3, r2-4, r3-2, r3-4 kills read death UNVERIFIED), no `os.waitid`
(`t_dead_holders_do_not_keep_a_reservation_or_an_admission`), no `/proc` pid identity (the `t_look` and
`t_coverage_look` reservation races reserve on every caller), the `/private` alias of `$TMPDIR`
(`t_killed_run_return_unit_finds_a_big_root_clone`), and the test-process ancestry read
(`t_a_test_process_starts_no_real_unit`). No code changed, so there is no after run.

## NOT READ

- The run on Archmagi or SteveDesktop, where `./publish` runs it: COULD NOT LOOK from this Mac. The 63 s here is
  over the 40 s door budget, but the budget row was measured on Archmagi, and 20 failing tests here take paths a
  Linux run does not take. No claim about the door's time is made.
- The six UNRUN parts with real systemd units, and the stub agent's write-now drill: no user systemd here.
- `control.py`, `mod_owner_hold.py` and the other modules under test: their own queue entries.
