# WB-item-RIMMANDRAKE-FIX-ROUTER-REFUSES-ORDERED-READ-ON-OFF-MOD-20261209-205623

System: item:RIMMANDRAKE_FIX_ROUTER_REFUSES_ORDERED_READ_ON_OFF_MOD (the work router, design/specs/2026-12-07-one-decider/step3_every_start_asks_the_router.md). Worker: detached BENCH run on SteveDesktop, 2026-12-09.

| member | class | outcome | ledger |
|---|---|---|---|
| RIMMANDRAKE_FIX_ROUTER_REFUSES_ORDERED_READ_ON_OFF_MOD | REAL (work_router._check_start_hold refused a `pipe off <Mod>` row before the stop check could pass it by the order) | fixed at 4df40fd72b; ticket check rc=0 on the live control store | close 583c182ffa |

Fixed with no ticket: selftest_work_router Gemini overflow case was red on SteveDesktop only (the under_test patch turned on the snapshot read); pinned use_snapshot off (4df40fd72b). Polish: stale work_router line dropped from design/specs/2026-12-07-one-decider/polish.md (01ed38cbec). Fresh read: both code files already FLAGGED, so none is owed.

State: all members have an outcome. Bundle done.
