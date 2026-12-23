# WB-pipeline-reserve-1d4f25c4b95be08c-20261223-210423

- `RIMMANDRAKE_RESERVE_STALE_DESIGN_1D4F25C4B95BE08C`: REAL. `design/specs/2026-12-07-one-decider/reserve_work_boundary.md`
  says that a waiting ticket is not ready work. `LANE_REFUSES` in `src/RimMandrake/rimflow/reserve_work.py` left out
  `bundle_live` (waits for the live bundle of its home) and `bundle_hold` (waits for a larger bundle), so such a ticket
  held back every reserve job on an expiring account. Fixed test first in
  `selftest_reserve_work.t_a_ready_row_the_ticket_lane_refuses_does_not_block_reserve_work`.
- Reading for a later run: the other decisions of `list_dispatch.READY_ROWS` are `launch`, `slots_full`, `bundled`,
  `machine_load`, `pool_full` and `router_waits`. Each waits for room or a route, so each stays ready work.
