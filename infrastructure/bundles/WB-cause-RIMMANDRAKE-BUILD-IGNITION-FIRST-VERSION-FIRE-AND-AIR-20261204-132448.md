# Work bundle WB-cause-RIMMANDRAKE-BUILD-IGNITION-FIRST-VERSION-FIRE-AND-AIR-20261204-132448

Cause: RIMMANDRAKE_BUILD_IGNITION_FIRST_VERSION_FIRE_AND_AIR. Seat BENCH. State after group 1 (the only member): done.

## RIMMANDRAKE_PASS_ADVANCING_MOD_BLOCKERS_OVER_LOAD_LINE_LIST_WORK_FILLED_IT: REAL, fixed

- Cause: `list_dispatch._decide` held every Archmagi launch at the machine line alike. The urgent rule
  (`work_bundle.urgent_why`) reads only readiness-list BLOCKS, and Ignition has no readiness list. So a ticket that the
  Ignition build filed waited behind list work. A live bundle of its cause (`cause:<parent>`) also made it wait
  (`bundle_live`).
- b0690aab: `advancing_path_why` puts a Workshop ticket on an advancing mod's path (BLOCKS, title heading, parent home,
  or caused by that mod's work by `mod_work`). The ticket reads urgent, so it goes first and the hold never holds it.
  Over the machine line it takes one of the lane's own `max_live` slots while the load is under the alarm line
  (`path_room`, `alarm_load_per_core`). A path ticket of a `cause:` system with a live bundle reads `item:<id>`
  (`own_path_systems`). Promise `an-advancing-mod-path-ticket-starts-at-the-load-line`.
- Test: `t_an_advancing_mod_path_ticket_starts_at_the_load_line`, red on the base
  (`/mnt/d/ClaudeWork/scratch/advpath/red_base.log`), green on b0690aab. 492af99e adds its gather case, red on a plant
  where gather never sets `mod_path`.
- Polish 795f16c1: the `host_facts` line of `design/specs/2026-11-23-list-dispatch/polish.md`, red on a plant that kept
  the lane's count.
- Fresh read of b0690aab: one finding raised and withdrawn by the reader
  (`/mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/b0690aab7bbe72ba1e251eac75cfe225dcd40073`).
- Live: a dry `list_dispatch.py tick` on the live ledger (SteveDesktop) ran clean. With every known mod as advancing,
  9 tickets read on a path. No path ticket stood over the machine line during the run. The first lane row that reads
  `path_pass` is the live reading.
