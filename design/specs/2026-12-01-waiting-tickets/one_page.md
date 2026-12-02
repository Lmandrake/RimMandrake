# The tickets waiting on the Maturation graph

**MEASURED 2026-12-01, 11:22:48 PM PST.** 16 open tickets nobody was on, 12 non-mod and 4 mod. The 11:13:10 PM Workshop tick offered 0 ready to start. The live page at 11:21 PM showed the same split. I ran `maturation_now.gather` on main `5a654325a90`, read `trend.waiting_ids` and `trend.ready.groups`, and joined each ID to its title in the same ledger replay. The two ID lists have 12 and 4 distinct entries, equal their graph bins, and the graph reports zero replay mismatches. Long ledger titles are shortened below.

| Plain title | Group on the graph | What the tick or ticket actually said | Ticket ID |
|---|---|---|---|
| Restore the pool-room health reading | Non-mod · switched off or held | `off`. Claude start pause until the Dec 2 noon account reset. | `LIVE_RESTORE_RM_POOL_ROOM` |
| Verify the BENCH restart was seen | Non-mod · switched off or held | `off`. Same Claude start pause. | `OPS_RESTART_UNSTICK_BENCH_YCVY_ZEXY` |
| Measure dirty scratch clones at run start | Non-mod · switched off or held | `off`. Same Claude start pause. | `OPS_SCRATCH_DIRT_MEASURE_AT_START_SANF` |
| Build a Gemini worker on the Work Desktop | Non-mod · switched off or held | `off`, `ct_000452`. The Work Desktop builds it. Archmagi and SteveDesktop starters stay off it. | `RIMMANDRAKE_BUILD_GEMINI_WORKER_ON_WORK_DESKTOP_MARKED_TICKETS` |
| Run the Archmagi Gemini reviewer on a timer | Non-mod · switched off or held | `off`, `ct_000419`. The Conductor starts this job directly. The Claude lane already took it once by mistake. | `RIMMANDRAKE_RUN_GEMINI_REVIEWER_ON_ARCHMAGI_BY_TIMER_NOT_BY_HAND` |
| Slim the filing, claim and close gates | Non-mod · switched off or held | `off`, `ct_000492`. Gates Slim ended with work left that Cards Wiring held. | `RIMMANDRAKE_SLIM_FILING_CLAIM_AND_CLOSE_GATES_FORM_ONLY_REFUSALS` |
| Blind review of the work router | Non-mod · could not look | `codex_built`. Codex read the files. The Sonnet judge waits for the code review pause to lift at noon Dec 2. Now **waiting for review or landing**. | `RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_824A12E448_BLIND` |
| Prove which of nine offered tickets belong to held mods | Non-mod · could not look | `ordered`. Marked for Gemini. A Claude starter never takes it. Now **waiting for the assigned provider**. | `RIMMANDRAKE_PROVE_NINE_OFFERED_TICKETS_BELONG_TO_HELD_MODS_BEFORE_PARKING` |
| Read the pick-image fix with fresh eyes | Non-mod · could not look | `codex_order_waits`. Ordered to Codex, but the check reads review records and this lane expects Claude to supply the fresh-reader brief. Now **waiting for the assigned provider**. | `RIMMANDRAKE_READ_FIX_4BE60860A3_WITH_FRESH_EYES` |
| Repair a refused close in the same run | Non-mod · could not look | `ordered`. Marked for Gemini. Its Work Desktop attempt could not publish and left an outside-review branch. Now **waiting for the assigned provider**. | `RIMMANDRAKE_REPAIR_REFUSED_CLOSE_IN_SAME_RUN_NOT_COLD_CLOSE_FIX` |
| Run Work Desktop Gemini tickets side by side | Non-mod · could not look | `ordered`. Marked for Gemini. A Claude starter never takes it. Now **waiting for the assigned provider**. | `RIMMANDRAKE_RUN_GEMINI_WORKER_SLOTS_SIDE_BY_SIDE_ONE_TICKET_AT_A_TIME_TODAY` |
| Let Gemini take whole jobs and unmarked checked tickets | Non-mod · could not look | `ordered`. Marked for Gemini. A Claude starter never takes it. Now **waiting for the assigned provider**. | `RIMMANDRAKE_WIDEN_GEMINI_WORKER_TO_WHOLE_JOBS_AND_UNMARKED_CHECKED_TICKETS` |
| Gemini efficiency audit of both pipelines | Mod · waiting | The title names FlowWorks. Lane decision `off`, `ct_000449`, while the audit job runs and the Conductor gives the owner its report. | `RIMMANDRAKE_AUDIT_PIPELINE_CEREMONY_WITH_GEMINI_AFFORD_NOT_RIGOR` |
| Install the approved cold smelter art | Mod · waiting | `mod_work`. Its paths are in WreckedMachines. It waits for that mod's Maturation run. | `RIMMANDRAKE_INSTALL_APPROVED_SMELTER_ART_COLD_BASES_LAYERS_KEPT` |
| Restore the Moving Dunes sand count on load | Mod · waiting | The graph matches Pyrelands in the title. The Workshop lane says `mod_work` because its paths are in MovingDunes and routes it to that mod's Maturation run. | `RIMMANDRAKE_REPAIR_DUNE_MASS_CAP_FORGETS_SAND_ON_LOAD` |
| Fix venom death and tending checks in the Pyrelands test | Mod · waiting | `mod_work`. Its paths are in Pyrelands. It waits for that mod's Maturation run. | `RIMMANDRAKE_REPAIR_PYRE_VENOM_SCENE_MISREADS_DEATH_AND_TEND` |

## Why the page could not look

All six rows in the measurement were reader faults. The lane returned a decision and a reason in each row. `maturation_nonmod.group_of` sent the three unfamiliar decision names to its unknown fallback. The fix teaches the reader those names. The regression test failed on real row shapes before the fix, passed after it, and still reports an unfamiliar decision as unreadable.

The 10:13 PM tick retained aggregate counts in `dispatcher/list_dispatch/ticks.jsonl`, while its per-ticket `reading.json` has been replaced. Replaying the ledger at 10:14 PM with later lane rows whose decision timestamps reach back to that tick gives the reported five unreadable rows: the work-router review and the four Gemini orders above. It gives 13 non-mod overall. The seventh switched-off row and the complete 10-mod roster could not be verified from the surviving inputs. The pick-image fresh read was filed later at 10:39 PM.

Both review checks still reported dirty paths on main. The nine-ticket proof and both Gemini expansion selftests were absent on main. The same-run close repair left branch evidence at `d6d1a89ceb3` and the worker recorded a publish failure at `3369e93213a`. Its acceptance test was absent on main. None of the six had proof for closure. A later reading briefly counted **Name the art jobs on Fleet Now** as unreadable from an old `gemini_live` row. That job's own code `5a654325a90` and closure `4e276750480` were already on main by the time of the comparison. Both art naming selftests passed here.

## Who set the switches and what still holds

| Switch | Who set it | Standing tonight |
|---|---|---|
| Claude start pause, covering three measured tickets | Owner's words at 2:40 PM Dec 1, recorded in `list_dispatch.json` by `9341e0144ae` | Active until Wed Dec 2 at noon PST. |
| Work Desktop worker, `ct_000452` | Conductor, BENCH on Archmagi at 4:34 PM | The worker and its boundary exist. Its status records two marked fixes landed and the third publish failed. The location restriction and the three-ticket proof still matter. |
| Archmagi reviewer timer, `ct_000419` | Conductor, BENCH on Archmagi at 10:55 AM, carrying the owner's routing order | The later Gemini order at `6b4b8072a8c` supersedes the Codex routing reason and bars Claude. The Work Desktop returned it because the timer needs Archmagi. `rm-outside-reviewer-keep.timer` was absent, and the fleet run records showed no current whole job for the ticket. Use an Archmagi route before lifting. |
| Filing, claim and close gates, `ct_000492` | Conductor, BENCH on Archmagi at 9:36 PM | The named Cards Wiring hold ended. Act `ct_000496` lifted its own switch at 10:24 PM and `29f189e60df` removed its file block. This switch still reads OFF. Check the newer holds when routing the remaining work. |
| Gemini efficiency audit, `ct_000449` | Conductor, BENCH on Archmagi at 4:11 PM | The audit and addendum landed at `fec465ec430` and `ce5876e4bf7`. The Conductor log at 5:20 PM records that he gave the merged reading to the owner at 5:14 PM. The named lift condition is met. |
| Code review pause, behind the work-router review | Owner's Nov 29 6:22 AM card answer, recorded in `list_dispatch.json` | Active until Wed Dec 2 at noon PST. The read has returned and its judge waits. |

Commands for the Conductor to lift the two stale switches and the timer switch once its Archmagi route is set. The switches are still active.

```sh
./pipe on item:RIMMANDRAKE_SLIM_FILING_CLAIM_AND_CLOSE_GATES_FORM_ONLY_REFUSALS --why "Cards Wiring ended and its file block was removed"
./pipe on item:RIMMANDRAKE_AUDIT_PIPELINE_CEREMONY_WITH_GEMINI_AFFORD_NOT_RIGOR --why "The audit landed and the Conductor gave the reading to the owner at 5:14 PM"
./pipe on item:RIMMANDRAKE_RUN_GEMINI_REVIEWER_ON_ARCHMAGI_BY_TIMER_NOT_BY_HAND --why "The Gemini order supersedes the Codex order and the work is routed to Archmagi"
```

The measured Workshop queue had no ticket ready to start. The assigned Gemini work needs a run or a successful landing. The pick-image review needs a route that can supply its brief. The paused Claude starts and Sonnet review wait for the reset. The four tickets in the mod column are classified by the graph's mod rule, which also includes the audit because its title names FlowWorks.

## Page change

The badge job still owns `maturation_now.py` and `selftest_maturation_now.py` in the fresh main copy of `hands_off.txt`. The job folder holds `waiting-titles.patch`, with the Markdown and HTML title list and its regression test. The test failed before the change and passed after it. The 11:31 PM preview used the dispatch clone's live inputs: 15 non-mod and 4 mod, 19 title rows, 0 ready and no tickets in the unreadable group. Every row matched one waiting ID. Chromium measured a 260 px title area with vertical scrolling at desktop and phone widths. The live page still awaits the file hold's release.
