# Repair Codex orders with an unfinished check

Code: `src/RimMandrake/rimflow/codex_lane.py` and `src/RimMandrake/rimflow/list_dispatch.py`.
Tests: `src/RimMandrake/rimflow/selftest_codex_order_waits_moves.py`.

## ACCEPTS

Open Codex orders in the Workshop tick whose check is absent or fails and
runs no selftest or acceptance script. The tick reads the current check,
route, switches, holds, claims, and provider order. It also sees fresh-reader
tickets ordered to Codex.

## DOES NOT SURVIVE

If a provider change cannot be recorded, the lane reports the failure and
tries again on a later tick. It uses the ledger order that it can read.

## PROMISES

- **the lane sends the whole item with a check first**. An eligible offline
  ticket goes to Codex as a whole item with a brief to write its boundary and
  see its check fail before making the fix. This route also takes a ticket
  whose check has yet to be written, including one due for Shape.
- **the lane returns incompatible work with a note**. Fresh reads, work that
  needs a different route, and a check-first attempt that ended without
  completing its check repair go to the Claude lane. The ledger provider
  change records the reason and the next step. A dry tick reports the route
  without changing the order. Workshop reads the form of a mod ticket's check
  and leaves its execution to the mod pipeline.
- **the form repair respects launch gates**. A held, switched-off, paused,
  parked, claimed, or already running ticket starts no repair and keeps its
  order. The shared machine, Codex slot, and Codex share gates still govern
  sends. A passing check, a blind existing check, and a Codex review of new
  machinery keep their own routes.

## LIMITS

The existing Workshop account, slot, and machine limits govern sends. The
selftest uses the real scheduler and packet writer with fake launch and
ledger boundaries. These offline cases decide the route and brief.
