# Ticket pickup preflight compatibility

The pickup check stopped 0 of 853 claims in the week of the slender pipeline audit.
At least 751 returned a failed reading. [The Gates boundary](../2026-12-01-slender-pipeline/gates/boundary.md)
records the change. The original contract and readings are in Git history.

Code lives in `src/RimMandrake/rimflow/cli.py` and `src/RimMandrake/rimflow/ticket_preflight.py`.
Tests are in `src/RimMandrake/rimflow/selftest_preflight_enforce.py` and its sandbox CLI test.

## PROMISES

- **legacy-preflight-is-quiet.** The legacy pickup CLI and Shadow API accept their old inputs
  without a reading, a refusal, or a timing row. Claim and start still check whether the item
  is parked. The filing diagnostic can report a missing path while the item is filed.
- **historical-timing-rows-still-read.** The timing report still counts prior pickup
  attempts and their verdicts.

Offline simulation is enough. A sandbox ledger, a missing path and planted timing rows decide these promises.
