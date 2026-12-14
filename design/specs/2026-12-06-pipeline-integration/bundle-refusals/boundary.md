# Boundary for work bundle refusals

Code: `src/RimMandrake/rimflow/work_bundle.py`, `src/RimMandrake/rimflow/list_dispatch.py`,
`src/RimMandrake/rimflow/handoff_record.py`, `src/RimMandrake/rimflow/codex_lane.py` and
`src/RimMandrake/Utils/owner_queue.py` and `src/RimMandrake/rimflow/work_router.py`.

Offline simulation. The test runs the real bundle finish, journal and ticket tick with
temporary stores and simulated launches and ledger acts.

## ACCEPTS

A bundle member's classified refusal with evidence. The evidence names the act,
holder, next version, hold or destination home when the route needs that information.
An external block names the condition that releases it. A refusal can name a
ledger prerequisite with `item:<ID>` so the block lifts when that item closes.

## PROMISES

- **fix-unknown-gets-one-work-run-then-one-consult.** Try 1 starts a solo Opus work run
  with the bundle's evidence. When that run ends and the ticket still fails, try 2
  starts a read-only Opus consult on the failed approaches. Each launch consumes
  one action even if the lane ticks again before the run ends.
- **owner-act-gets-a-dated-wait.** The lane records a dated wait naming the act.
  The owner's review page can read the act during the wait.
- **next-version-gets-a-block-and-no-run.** The lane records a block that names
  the next version as the condition for release.
- **a-shadow-refusal-stays-with-the-old-reader.** The bundle writes a shadow
  record with the old line. The inbox delivers the record when the writer is live.
- **no-tool-uses-an-alternate-host.** The work router excludes the host that
  refused. The ticket waits for an eligible alternate.
- **a-remote-bundle-delivers-once.** The host leaves its refusal in the bundle
  record. The Archmagi lane copies it to the journal. A delivery retry preserves
  the existing record even when the lane has already settled it.

A refusal on a ticket that already holds a wait or a block (most often the
bundle's own) is settled with that park: the lane writes no second park, and
the settle act starts `already parked (<kind>)`. Unsettled, the record would
pass its inbox limit and read to the Conductor as a late receiver. Three cases:

- **owner-act-on-a-ticket-the-bundle-already-waited-is-settled.** The ticket
  holds the bundle's own dated wait, in other words than the lane's.
- **held-on-a-blocked-ticket-is-settled.** The ticket is blocked already.
- **other-mod-naming-no-mod-on-a-blocked-ticket-is-settled.** The refusal names
  no `mod:<name>`, and the ticket is blocked already.
- **a-router-alarm-about-a-closed-parked-or-started-ticket-is-settled.** The
  work router's records that no lane step takes (route `elsewhere`: a
  launch-failed or no-tool alarm) are answered by their ticket: closed (`ticket
  is <state>`), parked (`already parked (<kind>)`), or run since the record
  (`work started as <unit>`). A record with no ticket, or whose ticket is open,
  unparked and not run since, stays, and past its inbox limit the Conductor
  reads it as a late receiver.
