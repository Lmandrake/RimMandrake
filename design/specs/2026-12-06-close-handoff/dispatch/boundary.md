# Boundary for close-refused hand-off dispatch

Code: `src/RimMandrake/rimflow/list_dispatch.py` (`close_inbox`, `safe_close_inbox`, `_close_handoff_cause`,
`_prior_close_fixes`, `close_handoff_brief_text`, `_report_close_fix_failure`, and the close-refused inbox path in
`gather`, `_decide`, `execute`, and `tick`). Design: `design/specs/2026-12-06-pipeline-integration/design.md` §5.3.
Tests: `src/RimMandrake/rimflow/selftest_handoff_record_close_dispatch.py`.
Item: `RIMMANDRAKE_CONSUME_CLOSE_REPAIRS_FROM_HANDOFF_INBOX`.

Offline simulation: yes. The selftest drives real `rimflow close` refusals into a temporary ledger and hand-off journal,
runs `list_dispatch.gather` and `list_dispatch.tick` with fake launch/need hooks, and reads the resulting inbox,
attempts, briefs, and Conductor escalations without touching live state.

## ACCEPTS

- Delivered `close-refused-first` hand-off records in `list_dispatch`'s inbox (`reason == "close-refused"`,
  `route_row == "close-refused-first"`, naming a ticket) alongside the ticket lane's ledger facts, run-liveness facts,
  and state file.

## DOES NOT SURVIVE

- An unreadable hand-off journal (`OSError` / corrupt JSON line) is logged to stderr and leaves the inbox empty for that
  tick rather than crashing the lane.
- Records for tickets not yet visible in the tick's ledger stay unsettled in the inbox until the ticket appears.

## LIMITS

- One cold `close_fix` run per distinct refusal cause per close episode (between `ticket closed` events). Danger:
  without a per-cause cap, a gate that a run cannot satisfy would launch `close_fix` runs forever; without scoping by
  cause, fixing cause A and hitting distinct cause B would prematurely escalate to the Conductor. Evidence:
  `design/specs/2026-12-06-pipeline-integration/design.md` §5.3 (95 close-refused lines over 41 items).

## PROMISES

- **a-close-refusal-waits-while-closing-run-holds-ticket.** While a closing run still holds the ticket (live run, live
  bundle, lease `run_hold`, external `claimed` lease), when liveness is unreadable (`runs_blind` / `run_hold_blind`),
  when the prior lane run is unseen, or when the ticket or lane is switched off/paused, the tick launches no `close_fix`
  run and leaves the hand-off record unsettled in the inbox.
- **an-ended-refusal-launches-one-close-fix-and-settles.** After the closing run has ended, the tick consumes the
  `close-refused-first` record, launches one `close_fix` run whose brief carries the refusal's repair (stating only the
  `rimflow guard` act for a non-alarm guard refusal, and preserving a live-promise retry command verbatim), settles the
  inbox record so no `receiver-late:list_dispatch` appears after 25 hours, and leaves the record unsettled if the launch
  fails.
- **a-distinct-cause-gets-its-own-close-fix-run.** After a `close_fix` run for one refusal cause ends and `rimflow close`
  refuses for a distinct cause, the tick consumes the new record, launches one `close_fix` run briefed for the new cause,
  and settles it without escalating to the Conductor.
- **a-repeated-cause-after-close-fix-reports-to-conductor.** After a `close_fix` run for a cause ends and `rimflow close`
  still refuses for that same cause, the tick launches no second run, stops the ticket, settles the inbox record, writes
  one `close-fix run ended, close still refused (...)` record routed to `Conductor` (`close-fix-failed`) naming the run
  and refusal, and emits the Conductor need line.
- **a-reopened-ticket-starts-a-fresh-close-fix-episode.** After a successful `ticket closed` record and a reopen, new
  refusals for causes tried in the earlier episode start a fresh episode and each distinct cause gets its own `close_fix`
  run again.
- **a-closed-or-non-lane-ticket-settles-without-launch.** A `close-refused-first` record for a closed, `mod_work`, or
  filer-owned (`owed`) ticket settles without launching a run so it never produces `receiver-late:list_dispatch`; and
  `gather` lists open tickets with pending `close-refused-first` records (including unchecked tickets) with their
  liveness and launch-gate facts populated.
