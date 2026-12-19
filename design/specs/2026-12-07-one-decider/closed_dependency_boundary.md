# BOUNDARY: clear blocks on finished tickets and show waits with no end event

Item `RIMMANDRAKE_CLEAR_BLOCK_ON_FINISHED_TICKET_BY_PROGRAM`. Design: `design.md` sections 3 and 6.1 beside this page,
and `tickets.md` section `RIMMANDRAKE_CLEAR_BLOCK_ON_FINISHED_TICKET_BY_PROGRAM`.

Code: `src/RimMandrake/rimflow/list_dispatch.py` (`block_end`, `block_wait_scan`, `unblock_item`,
`report_dropped_dependency`, `block_wait_step`, `collect_no_end_waits`, `gather`, `tick`, `_tick`, `run_now_reading`,
`_print`),
`src/RimMandrake/rimflow/start_check.py` (`dependency_reading`),
`src/RimMandrake/rimflow/cli.py` (`cmd_unblock`, `_file`, `cmd_file_set`),
`src/RimMandrake/rimflow/handoff_routes.json` (kind `blocked on a dropped item`, row `dropped-dependency`).
Tests: `src/RimMandrake/rimflow/selftest_closed_dependency.py`,
`src/RimMandrake/rimflow/selftest_accept_closed_dependency.py`.

## ACCEPTS

- Open ledger items with a block (`--on`, `--until`, `--kind`, `--lift-at`) or a dated wait (`--until`, `--reason`),
  scanned by `block_wait_scan`.
- Ticket lane decision rows (`chain_stop`, `reshape`, `routed`, `waiting`), read by `collect_no_end_waits`.
- `rimflow unblock <ID> [--reason R] [--note TEXT]`: lifts the block and, when `--note` is given, appends one ledger
  `note` event in the same command and publish.
- `rimflow file <ID> ... --blocked-on <ITEM>` and `rimflow file-set`: writes each ticket and its block under one lock
  and one publish so no lane pass reads the ticket without its block.

## DOES NOT SURVIVE (not promised)

- An item owned by a seat that `BENCH` cannot unblock under `model._who_refusal`: `unblock_item` returns the nonzero
  refusal and `block_wait_step` records the refusal in `unblock_failed` without crashing the tick.
- A wait whose timestamp was never written to the ledger or lane state: wait age reads `COULD NOT LOOK`, never `0`.

## PROMISES

- **block_on_closed_item_is_cleared.** On an applied ticket lane pass when `ticket_lane.enabled` is true and
  `pipeline_pause.blocks` is clear, `block_wait_step` clears satisfied item-blocks. Every open ticket blocked on
  predecessor items that reached the requested level (or dropped with `--release-dependents`) is unblocked via
  `rimflow unblock` with one note naming the predecessor item(s). A dry, disabled, or paused pass writes nothing, and
  `--only` restricts `block_wait_step` to the named items. Once unblocked, later passes do not unblock or note the
  ticket again, and the ticket is ready on the next pass.
- **block_level_is_respected.** A block that asks for `--until validated` stays blocked while the predecessor is only
  `built` (not unblocked or noted); the block clears once the predecessor reaches `validated` or `done`. A block that
  asks for `--until done` (the default) stays blocked while the predecessor is `built` or `validated`, and clears at
  `done`. A block that asks for `--until built` clears at `built`, `validated`, or `done`.
- **dropped_dependency_is_handed_to_the_conductor.** An open ticket blocked on a predecessor that was `dropped` without
  `--release-dependents` (directly or through a supersession chain) is not unblocked and stays blocked. On an applied
  pass when `ticket_lane.enabled` is true and `pipeline_pause.blocks` is clear, `block_wait_step` writes one hand-off
  record (`kind: "blocked on a dropped item"`, `outcome: "alarm"`). The record routes via `handoff_routes.json` row
  `dropped-dependency` to `Conductor`, stating that the work may be dead. Later passes while the ticket and block stay
  unchanged write no duplicate record (`dropped_told` skips the call; `handoff_record.write` folds repeats on the same
  unsettled case).
- **wait_without_end_event_is_shown.** `collect_no_end_waits` collects open tickets that wait or stay blocked with no
  end event and lists those tickets in `reading.json` (`no_end_waits`). Included ledger cases are a non-dropped block
  with no open predecessor and `block_end` equal to `None`, or a wait with an unreadable date. Included lane rows are
  `chain_stop`, `reshape`, a `routed` row with no `resumes` event, or a `waiting` row with `wait_unreadable`. A block on a `dropped` predecessor without `--release-dependents` is
  classified as `dropped` by `start_check.dependency_reading`, not listed in `no_end_waits`. `list_dispatch.py status`
  prints each `no_end_waits` entry as `no end event` with the measured age; a run-now `--only` tick preserves the prior
  full reading's `no_end_waits` via `run_now_reading`. The pass files nothing and refuses nothing for those tickets. A
  waiting or blocked ticket naming a real end event (open predecessor, future dated wait, owner/time/external/live
  block with a valid lift, or route with `resumes`) is not listed as `no end event`.

## LIMITS

No new limit, cap, or deadline. `unblock_item` reuses `list_dispatch.EFFECT_TIMEOUT_S`.

## Offline simulation: yes

`selftest_accept_closed_dependency.py` and `selftest_closed_dependency.py` run the real `cli.py`, `list_dispatch.py`,
`start_check.py`, `handoff_record.py`, `model.py`, and `priority.py` code against a fake clock, fake launcher/runner,
a temporary ledger (`RIMFLOW_LEDGER`), a temporary hand-off journal (`RM_HANDOFF_JOURNAL`), and a temporary lane state
folder (`RM_LIST_DISPATCH_DIR`). No logic is copied and no live state is written.
