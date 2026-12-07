# Boundary for filing a ticket that needs Shape

Code: `src/RimMandrake/rimflow/cli.py` (`_file`), `src/RimMandrake/rimflow/list_dispatch.py` (Shape intake
and reporting), `src/RimMandrake/rimflow/handoff_routes.json` (the filing writer), and
`src/RimMandrake/rimflow/handoff_record.py` (settlement on close).

Item `RIMMANDRAKE_SHAPE_UNSHAPED_TICKETS_AT_FILING_NOT_AT_CONDUCTOR`. See
`design/specs/2026-12-06-pipeline-integration/design.md` §5.5 for the measured wait and §7 for the migration.

Offline simulation runs the real CLI and journal on temporary state. A fake launcher exercises the dispatch tick.

## ACCEPTS

An accepted `rimflow file` command and the dispatch tick's current ledger view. A record for a ticket still
awaiting publication stays in the inbox until the tick can see the ticket.

## DOES NOT SURVIVE

An unavailable journal may lose the record. The filing still stands and the lane can take the ticket from the ledger.

## PROMISES

- **filing-without-a-check-delivers-one-intake-record.** Filing a ticket with no check or route delivers one
  `no-check` record to `list_dispatch`. A checked ticket, a refused filing, and a filer-owned act give no record.
- **a-journal-failure-leaves-the-filing-in-place.** The CLI reports the failed write and accepts the filing.
- **the-lane-settles-intake-when-it-acts.** A dispatch tick reads the filing record for normal Shape intake. The
  lane's gates still apply. A start or a disposition visible in the current ledger answers the record.
- **a-failed-intake-reports-its-real-cause.** A run that ends unshaped reports `fix-unknown` with its unit as
  evidence. Launches that never started report `launch-failed`. The lane writes these beside its old lines during
  the shadow period.
