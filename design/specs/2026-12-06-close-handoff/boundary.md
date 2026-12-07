# Boundary for the rimflow close hand-off

Code: `src/RimMandrake/rimflow/cli.py`, `src/RimMandrake/rimflow/list_effect.py`,
`src/RimMandrake/rimflow/handoff_record.py`, and
`src/RimMandrake/rimflow/handoff_routes.json`. Design: pipeline integration §5.3.
Tests: `src/RimMandrake/rimflow/selftest_handoff_record_close.py`.

Offline simulation uses the real close command and hand-off writer with a temporary ledger and journal.

## ACCEPTS

- Close attempts that reach the ledger command, including a close that waits for a live promise.

## DOES NOT SURVIVE

- The ledger and hand-off journal are separate writes. A journal failure is reported to the closer, and the ledger
  keeps the result it already recorded.

## PROMISES

- **each-close-refusal-names-its-repair.** Each cause in `CLOSE_CAUSES` writes a refusal to the hand-off journal with
  the original refusal as evidence and the repair in `next_act`. Different causes on one open ticket are different
  cases. The first refusal routes to the ticket lane.
- **a-close-writes-one-done-record.** A successful close writes one `ticket closed` record for the ticket. A refusal
  on a closed ticket goes to nobody. The done record settles pending close refusals for that ticket.
- **a-close-after-reopening-starts-a-new-episode.** The next refusal starts at try 1 and a new successful close
  writes its own done record.
- **a-pending-live-promise-records-its-repair.** The ticket stays open and the journal records the exact retry from
  the live promise gate.
