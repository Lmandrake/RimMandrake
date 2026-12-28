# Boundary: a ticket whose work is done closes

Code: `src/RimMandrake/rimflow/ticket_close.py`. Test: `src/RimMandrake/rimflow/selftest_ticket_close.py`. Version 0.1.0. It
replaces the two timers of the Workshop Pipeline that closed tickets every 10 and 15 minutes. `upkeep.py` starts one pass an
hour. It costs no model.

## ACCEPTS

- **the-open-tickets.** Each open ticket of the ledger that has an outcome check (`list_effect.py`) or that an alarm rang.
- **the-live-runs.** The records of the detached runs, and the leases in the ledger.

## DOES NOT SURVIVE (not promised)

- **a-done-ticket-within-the-hour.** A ticket stays open until the next pass.
- **a-lost-reading.** When `reading.json` is lost, a refused close is sent and told one more time.

## PROMISES

- **tickets-close-only-when-done.** `ticket_close.py` closes an open ticket when its outcome check holds. A check that fails
  or cannot be run closes nothing.
- **tickets-an-alarm-closes-on-its-clear-reading.** A ticket that an alarm rang closes only after the alarm read clear since
  its newest ring, as a true reading, and only when a check that it has holds.
- **tickets-a-run-owns-its-close.** A ticket with a live run or a live lease is not closed here; neither is any ticket when
  the runs cannot be read.
- **tickets-a-refused-close-is-said-once.** A close that `rimflow close` refuses is told to the Conductor one time, and the
  same close is not sent again until the ticket changes.

Offline simulation: yes. Stand-in tickets and calls, a temporary folder; no live ledger, store or unit.
