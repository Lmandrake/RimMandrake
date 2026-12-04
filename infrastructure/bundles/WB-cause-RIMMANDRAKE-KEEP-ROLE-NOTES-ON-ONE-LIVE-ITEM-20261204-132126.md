# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261204-132126

State: done. 3 members, 3 closed.

- `OPS_INGAME_VISIT_NO_PROGRESS_FYQL`: class ALREADY FIXED (a true reading). Causes fixed by others before this run:
  Ignition live pass 3 hang (012ba550) and visit routing (da189f22d3). The alarm cleared at 2026-12-04T12:35:05Z. At
  13:23Z the clock read 1.5 h on Ignition visit 1, with 17 checks owed. Closed 7c2c019f6a, `--ring-class true-reading`,
  `--live role=Operations max_age=2d`.
- `LIVE_RESTORE_RM_ARTPIPED`: class REAL. Cause: `./sync` at the start of rm-artpiped fetched 10 days of commits (243 s,
  measured). systemd's 90 s start default killed it 27 times and left 22 GB of tmp packs. Live repair: stopped the
  unit, deleted the tmp packs, fetched by hand and started the unit (active, NRestarts 0). Permanent fix e5523b9ac3:
  the unit sets `SEAT_SYNC_GIT_TIMEOUT=2700` and `TimeoutStartSec=infinity`. The new promise
  a-sync-at-start-outlasts-its-git-guard was red on the old unit (90 vs 300) and is green now. Installed on Archmagi
  (`TimeoutStartUSec=infinity`). The deadman sweep closed the item as running again. A fresh read of e5523b9 passed
  the unit, and the reader withdrew its own two findings.
- `SELFTEST_FIX_FLOWWORKS_PIT_DRAW_CENSUS_RED_YRPSMU_FVFT`: class REAL. Ignition's HeatAshSky.cs (a tint on sunlit
  water terrain) is now listed as a lighting effect, in 95265bb5a8. Before the fix the census was red for UNCLASSIFIED;
  after it, that line is gone. Operations closed the item on 95265bb5a8 after a PASS on origin/main. The fresh read is
  UNRUN: `fresh_reader.py` refuses while the owner's `pipe off mod:FlowWorks` act (ct_000395) stands. To run it after
  the lift: `python3 src/RimMandrake/rimflow/fresh_reader.py read --fix 95265bb5a8 src/RimMandrake/FlowWorks/selftest_flowworks_pit_draw_census.py`.

Not filed (fails test 1): the in-game visit clock (`ingame_testq` bridge_checks) counts only rows in
`visit_N/rows.jsonl`. It does not count a builder's early rows, which Stage 6 reads as rows of visit N. So a builder
that works for more than 4 h with only early rows can ring the alarm. That has not happened yet.

Next: nothing in this bundle.
