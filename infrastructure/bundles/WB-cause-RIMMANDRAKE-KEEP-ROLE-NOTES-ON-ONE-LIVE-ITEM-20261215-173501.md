# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261215-173501 (cause:RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM)

Unit: rm-detached-bench-rimmandrake-fix-tip-check-red-08caecb6-1797356118, seat BENCH, SteveDesktop. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_FIX_TIP_CHECK_RED_08CAECB6 | REAL | closed at d3516b519438 | d3516b5194 (bridge doubles stub the bay), d9514485e9 (fresh-reader repair) | rm-tip-check.service on Archmagi 2026-12-15 09:53 PST at 28b5df5e0782: 60 green, 0 red on main, 0 NEW red, pointer MOVED from 60174be71d81 |

Group 1 (one cause): e7dcbe9e3f made `walk_save.build` (GimmeSomeSlack review) call `wall_feed_station.stage_bay` for the
no-conduit wall lamp bay. The two bridge doubles of `src/RimMandrake/Utils/selftest_walk_order.py` returned no `success`
for `cplace`, so `stage_bay` read every lamp as refused and `build` raised. Both doubles now patch `stage_bay`. The
visit-order assertion now requires the bay in station 33's planned rect right after station 33, and a refused bay must raise.
A planted fault (the bay call removed from `walk_save.build`) turns the test red. The ticket's note named 60174be71d81
as the pointer it held; that commit did not touch the test.
The fresh reader (Codex) found a TEST GAP (signpost topic/range pairing) and landed its repair at d9514485e9.
