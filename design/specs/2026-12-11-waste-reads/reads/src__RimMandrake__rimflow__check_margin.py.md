# Whole waste read: check_margin.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 185.
Read all 49 lines at origin/main `14395e2869a6e74e2e0f3cbafa2a4aa50c426da5` on 2026-12-16 at about
09:30 PST, by detached waste worker w4 on the Work Desktop (macOS). Source SHA256:
`41388c37fcd3fb583455d8681a62c2424a08c065cc7197ecb63dfc1f31491804`. The local source matched origin/main.

## Before the read

No reads/ report covered this file. The newest clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`, dated 2026-11-19. That date is before the 2026-12-11
queue start, so the read was still owed. The source's newest commit is `2c71850741` (tuning tripwires).

## Callers

- `src/RimMandrake/rimflow/judge_certificate.py:982`: `run_offline` calls `CM.parse(r.stdout)` once for each
  offline test that it runs. This is the recurring path: `maturation.py certificate --run`, which the maturation
  dispatcher and builder runs start. The call happens once per test subprocess, after the subprocess ends.
- `judge_certificate.py:1090-1091`: the thinnest-margin listing calls `CM.thinness` for each stored margin row:
  one `min` call and one extra call per test that printed margins.
- `design/concepts/Pyrelands/version/pilot_throwaway/make_test_table.py:221`: a throwaway pilot script.
  Nothing recurring runs it.
- `selftest_maturation_tripwires.py`: `t_margin_line_round_trips` and the certificate margin cases.
- Writers of the line (`check_margin.line`): only the selftest. `git grep` on origin/main found no mod check that
  prints a MARGIN line. Each test therefore stores `margins: []`. This matches the page's own note:
  "margin not printed" until a check calls `check_margin.line`.

## Findings, each measured

- **Wasteful work: none significant.** `parse` scans each line of a test's stdout once with one precompiled
  regex. On this Mac, a 100,001-line stdout with one MARGIN line took 6.8 ms per parse (mean of 5 timeit
  runs) and returned 1 row. The surrounding test subprocess takes seconds (the 2026-11-16 certificate runs
  took 64 s to 759 s for each mod). So the parse cost is below 0.01% of the run. No fix.
- **Growth with no bound: none.** The module keeps no state. `parse` returns one row for each MARGIN line in
  one test's output, and that output is already held in memory by `subprocess.run`.
- **Dead code: none.** `text` is used by `line`. `line` is the documented writer, and it has a selftest. It has
  no production caller yet, but the page names it as the T2 interface that a check must call. So it is a
  promised API that nothing uses yet, not a retired path. `parse` and `thinness` have live callers (above).
- **Two deciders of one fact: none.** The MARGIN grammar is defined only in `RX` and `text`, both in this file.
  `judge_certificate.py` decides nothing about the line format; it calls `parse` and `thinness`.
- **A requirement that is gone: none.** The T2 requirement (owner, 2026-11-16) and its page
  `design/specs/2026-11-19-maturation-tripwires/boundary.md` are current. `certificate --run` still lists the
  thinnest margins first.

Result: no waste or rot finding, no fix.

## Tests

`python3 src/RimMandrake/rimflow/selftest_maturation_tripwires.py`: rc=0, `PASS selftest_maturation_tripwires`
(no code changed, so one run serves as before and after).

## Not read

- Production use of the MARGIN line: nothing on origin/main prints one, so the cost of parsing real margin output
  is UNMEASURED. The parse timing above uses a synthetic input.
- The live dispatcher's `certificate --run` cadence on the Linux host: COULD NOT LOOK from macOS (no systemd here).
  The timing finding does not depend on the cadence, because the parse cost is bounded by the test's own run.
