# Polish: the long wait (a record; nobody takes lines from it)

- `verdicts.jsonl` on D: loses a line when two waits end in the same instant (29 of 30 lines kept with 2 at once, 2026-11-23).
- The promise one-verdict-line-last leaves out exit 7 STOPPED, and the promise a-stop-order-ends-the-wait sits after the "Later lists" line. `mutants.py` has no stop-store mutant.
