# Work bundle WB-item-RIMMANDRAKE-GUARD-ESTIMATED-CLOCK-TIMES-IN-LEDGER-TEXT-20261212-025003

| member | class | outcome | commit |
|---|---|---|---|
| RIMMANDRAKE_GUARD_ESTIMATED_CLOCK_TIMES_IN_LEDGER_TEXT | REAL | closed | 44e30fffd8 (guard), 3bf225c257 (fresh reader's repair) |

- Test: `src/RimMandrake/rimflow/selftest_ledger_clock_times.py`: 8 failures before the change, 0 after.
- Page: `design/specs/2026-12-11-ledger-clock-times/boundary.md` (7 promises, CLEAN).
- Live reading: this run's note with an unmarked time was refused on the real ledger (exit 2). The marked note passed (ledger 13f3a1e7d0).
- Also fixed: a check in `selftest_never_refuse_conductor.py` that was already red on origin/main (it expected the old order of the publish arguments).
- Restarts: 0. No member is left.
