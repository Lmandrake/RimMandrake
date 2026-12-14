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
- **a-refusal-on-a-parked-ticket-is-settled-with-its-park.** When the ticket
  already holds a wait or a block (most often the bundle's own), the lane writes
  no second park and settles the record with an act that starts `already parked
  (<kind>)`. An unsettled record would pass its inbox limit and read to the
  Conductor as a late receiver. Tests: `t_owner_act_on_a_ticket_the_bundle_already_waited_is_settled`,
  `t_held_on_a_blocked_ticket_is_settled`, `t_other_mod_naming_no_mod_on_a_blocked_ticket_is_settled`
  in `selftest_handoff_record_bundle.py`.
