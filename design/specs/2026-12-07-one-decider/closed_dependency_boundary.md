# BOUNDARY: clear blocks on finished tickets and show waits with no end event

Item `RIMMANDRAKE_CLEAR_BLOCK_ON_FINISHED_TICKET_BY_PROGRAM`. Design: `design.md` sections 3 and 6.1 beside this page,
and `tickets.md` section `RIMMANDRAKE_CLEAR_BLOCK_ON_FINISHED_TICKET_BY_PROGRAM`.

Code: `src/RimMandrake/rimflow/list_dispatch.py` (`block_end`, `block_wait_scan`, `unblock_item`,
`report_dropped_dependency`, `block_wait_step`, `collect_no_end_waits`, `gather`, `tick`, `_print`),
`src/RimMandrake/rimflow/start_check.py` (`dependency_reading`),
`src/RimMandrake/rimflow/cli.py` (`cmd_unblock`, `_file`, `cmd_file_set`),
`src/RimMandrake/rimflow/handoff_routes.json` (kind `blocked on a dropped item`, row `dropped-dependency`).
Tests: `src/RimMandrake/rimflow/selftest_closed_dependency.py`,
`src/RimMandrake/rimflow/selftest_accept_closed_dependency.py`.

## ACCEPTS

- Open ledger items with a block (`--on`, `--until`, `--kind`, `--lift-at`) or a dated wait (`--until`, `--reason`),
  plus the ticket lane's decision rows (`chain_stop`, `reshape`, `routed`, `waiting`, `blocked`).
- `rimflow unblock <ID> [--reason R] [--note TEXT]`: lifts the block and, when `--note` is given, appends one ledger
  `note` event in the same command and publish.
- `rimflow file <ID> ... --blocked-on <ITEM>` and `rimflow file-set`: writes each ticket and its block under one lock
  and one publish so no lane pass reads the ticket without its block.

## DOES NOT SURVIVE (not promised)

- An item owned by a seat that `BENCH` cannot unblock under `model._who_refusal`: `unblock_item` records the refusal in
  `unblock_failed` without crashing the tick.
- A wait whose timestamp was never written to the ledger or lane state: its age reads `COULD NOT LOOK`, never `0`.

## PROMISES

- **block_on_closed_item_is_cleared.** On an applied pass of the ticket lane, any open ticket blocked on one or more
  predecessor items that have all reached the level the block asks for (or been dropped with `--release-dependents`) is
  unblocked by the program via `rimflow unblock` with one note that names the closed predecessor item(s). A dry pass
  writes nothing. Once unblocked, later passes do not unblock or note the ticket again, and the ticket is ready on the
  next pass.
- **block_level_is_respected.** A block that asks for `--until validated` stays blocked while its predecessor is only
  `built` (and is not unblocked or noted); it clears once the predecessor reaches `validated` or `done`. A block that
  asks for `--until done` (the default) stays blocked while its predecessor is `built` or `validated`, and clears at
  `done`. A block that asks for `--until built` clears at `built`, `validated`, or `done`.
- **dropped_dependency_is_handed_to_the_conductor.** An open ticket blocked on a predecessor that was `dropped` without
  `--release-dependents` (directly or through a supersession chain) is not unblocked; it stays blocked, and an applied
  pass writes one hand-off record (`kind: "blocked on a dropped item"`, `outcome: "alarm"`) routed via
  `handoff_routes.json` row `dropped-dependency` to `Conductor`, stating that the work may be dead. Later passes while
  the block is unchanged write no duplicate record.
- **wait_without_end_event_is_shown.** An open ticket that waits or is blocked and names no event that ends the wait (a
  block with no open predecessor and `block_end` equal to `None`, a wait with an unreadable date, a `chain_stop` or
  `reshape` row, or a `routed` row with no `resumes` event) is listed in `reading.json` (`no_end_waits`) and printed on
  `list_dispatch.py status` as `no end event` with its age. The pass files nothing and refuses nothing for it. A waiting
  or blocked ticket that names a real end event (open predecessor, future dated wait, owner/time/external/live block
  with a valid lift, or route with `resumes`) is not listed as `no end event`.

## LIMITS

No new limit, cap, or deadline. `unblock_item` reuses `list_dispatch.EFFECT_TIMEOUT_S`.

## Offline simulation: yes

`selftest_accept_closed_dependency.py` and `selftest_closed_dependency.py` run the real `cli.py`, `list_dispatch.py`,
`start_check.py`, `handoff_record.py`, `model.py`, and `priority.py` code against a fake clock, fake launcher/runner,
a temporary ledger (`RIMFLOW_LEDGER`), a temporary hand-off journal (`RM_HANDOFF_JOURNAL`), and a temporary lane state
folder (`RM_LIST_DISPATCH_DIR`). No logic is copied and no live state is written.
