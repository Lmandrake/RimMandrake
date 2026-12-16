# Whole waste read: selftest_preflight_enforce.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 336.
Light pass (owner card 2026-12-16: finish at lower cost); no recurring caller:
checked `.claude/settings.json` for hooks, `src/RimMandrake/Utils/systemd` and `infrastructure/*/`
for a timer/service, and `./publish`'s own paths — grep found only the pipeline test registry
(`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_preflight_enforce.py.json`,
run at `./publish` on changed inputs, not a standing timer) and mentions in design/ledger prose.
`selftest_ticket_preflight.py:177` notes it covers the legacy pickup calls but does not import it.
No recurring caller found.

Read the whole file (97 lines). Source SHA256
`9113284fd9b3026226fc9625b71a96d4aa8a65909c96d23ed9b34bb2ec516b0c` at origin/main
`366b6e708191c49c6e03eefb5cc462b90228743e` on 2026-12-16.

## Findings

- Imports and module-level names (`json`, `os`, `subprocess`, `sys`, `Path`, `TemporaryDirectory`,
  `patch`, `TP`, `HERE`) each have at least one use in the file (checked by count, not by eye). No
  unused import, function, parameter or constant found. No dead code to fix.
- Polish, not fixed: `t_filing_asks_prose_only_of_the_expensive_list` builds its own sandboxed
  `cli.py file` subprocess harness inline rather than reusing a shared fixture; this is the only
  test in the file that shells out. Not touched (behaviour-preserving scope only).

## Tests

`python3 src/RimMandrake/rimflow/selftest_preflight_enforce.py`: PASS 14/14 (rc 0), unchanged —
run once before reading since no code was changed.

## NOT READ

Nothing outside this file.
