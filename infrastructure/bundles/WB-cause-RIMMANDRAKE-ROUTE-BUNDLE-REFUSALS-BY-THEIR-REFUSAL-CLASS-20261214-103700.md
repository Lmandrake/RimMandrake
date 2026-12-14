# WB-cause-RIMMANDRAKE-ROUTE-BUNDLE-REFUSALS-BY-THEIR-REFUSAL-CLASS-20261214-103700 (cause:RIMMANDRAKE_ROUTE_BUNDLE_REFUSALS_BY_THEIR_REFUSAL_CLASS)

Unit: rm-detached-bench-rimmandrake-cut-over-bundle-refusals-aft-1797244635, seat BENCH, SteveDesktop. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_CUT_OVER_BUNDLE_REFUSALS_AFTER_SHADOW_CENSUS | REAL | closed | 5905a073e6 (table start state live; a refusal on a parked ticket is settled), e09bc13302 (boundary), 8cb58acef5 (work_router reader; row elsewhere-no-ticket; codex_host test pin), 776c9d8737 and 84e088d68c (fresh-reader repairs) | Archmagi census 2026-12-14 2:55 AM PST: work_bundle form, live since 2026-12-07T17:28:58Z, 13 records, 0 old lines. rm-list-dispatch tick 3:25 AM PST settled the 4 overdue work_bundle refusals (`already parked (<kind>)`); tick 4:05 AM PST settled 8 of the work router's 13 records; `handoff_record.py inbox Conductor` shows no `receiver-late:work_router` line at 4:09 AM PST |

Group 1 (the cutover): Archmagi's handoff_writers.json had already switched work_bundle to live by hand on
2026-12-07 (the owner's words of 9:25 AM PST that day, the Conductor's act). The table's start state was the only
stale part; it now reads live with writers_since 2026-12-07T17:28:58Z. selftest_handoff_record_writers.py pins each
writer's state in both passes, so its shadow pass does not read the table.

Group 2 (one cause: the receiver did not settle): list_dispatch.apply_bundle_park returned `handoff_wait` and never
settled a refusal whose ticket already held a wait or block (4 of 7 open work_bundle records, all past the inbox
limit). The same gap held 13 records in work_router's inbox, which no program read apart from bundle refusals.
`router_alarm_answers` settles a ticketed record when its ticket is closed, parked or run since. Row
`elsewhere-no-ticket` sends a ticket-less no-tool or launch-failed record to the Conductor. The 5 ticket-less records
routed before that row were settled by hand at 4:09 AM PST, with an act that names the reroute.

Not the bundle's unit, fixed on sight: selftest_codex_host.py read the machine's own core count (red on SteveDesktop
since 7444410f12); it now pins Archmagi's 14 cores.

Context after the groups: 215160 tokens (GO ON) after group 1; not re-read after group 2.
Evidence: /mnt/d/ClaudeWork/scratch/wb_red/ (tests*.log, publish*.log, fresh*.log, codex_host*.log).
Still open: the list_dispatch inbox holds 68 late records from other writers (outside_review_lander 35, list_dispatch
24 and others); they are not bundle refusals and are outside this bundle's unit.
