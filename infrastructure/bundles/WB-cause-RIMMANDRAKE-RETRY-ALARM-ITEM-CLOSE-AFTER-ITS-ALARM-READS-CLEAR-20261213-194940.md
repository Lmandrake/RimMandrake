# WB-cause-RIMMANDRAKE-RETRY-ALARM-ITEM-CLOSE-AFTER-ITS-ALARM-READS-CLEAR-20261213-194940 (cause:RIMMANDRAKE_RETRY_ALARM_ITEM_CLOSE_AFTER_ITS_ALARM_READS_CLEAR)

Unit: rm-detached-bench-rimmandrake-find-why-cleared-alarm-items-1797191395, seat BENCH, SteveDesktop. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_FIND_WHY_CLEARED_ALARM_ITEMS_STAY_READY_FOR_DAYS | REAL | fixed, closing at a4b191fab43f | a4b191fab43f (fix), 4d3e399b49 (fresh-reader repair) | Archmagi lane tick 2026-12-13 1:05 PM PST closed SELFTEST_FIX_FLOWWORKS_STOCK_ELFQ_JHJJ (21:10:24Z) and RIMMANDRAKE_FIX_TIP_CHECK_RED_568C9EC8 (21:10:59Z) true-reading, closed_by_check |

Group 1 (one cause, three shapes): the 2026-12-07 close-after-clear path in `list_dispatch._decide` ran only for an
alarm item whose outcome check holds, and it counted only ops_watch's cleared note as the clear reading.
- `OPS_RED_OVERDUE_CHASE_AEUZ_LOAN`: no check and no split, so `listed` gave it no lane row.
- `OPS_DESIGNER_UNSTICK_READY_AND_WAITING_GZKV`: no check, and a route to the Conductor left from its 2026-11-26 ring,
  so the lane read it `routed` for 58 h.
- `LIVE_RESTORE_RM_POOL_ROOM`: rung by the live sweep, whose clear is its own `kept`; ops_watch never writes a note for
  a sweep ring, so the lane read it `stopped`.
Fix: the lane lists and closes a no-check alarm item on its clear reading (`_alarm_clear_close`, true-reading, a
`once:` live line when the item holds none); the sweep writes `live --by sweep`, and `alarm_facts` counts the sweep's
`kept` as the clear of an outage only the sweep rang. Page: design/specs/2026-11-29-true-reading-ring/boundary.md 0.5.0.
Test: src/RimMandrake/rimflow/selftest_list_dispatch_alarm_item_closes_on_its_clear.py, red on the base (11 FAIL, each
for the reported shape), green on the fix; selftest_true_reading_ring.py runs it per promise.

Fresh read: sealed on a4b191fab43f by a Codex reader; two TEST GAPs (production gather not exercised; a reading-settled
stale-guard refusal not exercised), repaired by the reader at 4d3e399b49; both tests green after.
Live: Archmagi's runner clone runs the verified pointer's code; the pointer reached the fix by the 12:55 PM PST tick, and
the 1:05 PM PST tick closed the two no-check alarm items that were stuck then (both alarms had read clear on 12-12/12-13).
Not covered: LIVE_RESTORE_RM_POOL_ROOM's own ring predates the sweep's tag, so it still needs a hand close (noted on it).
