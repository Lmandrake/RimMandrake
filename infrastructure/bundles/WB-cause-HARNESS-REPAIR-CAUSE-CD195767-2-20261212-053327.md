# WB-cause-HARNESS-REPAIR-CAUSE-CD195767-2-20261212-053327

System: cause:HARNESS_REPAIR_CAUSE_CD195767_2 (Pyrelands row blackrain_wash_vs_clear_patch). Worker: detached BENCH run, 2026-12-11.

| member | class | outcome | ledger |
|---|---|---|---|
| RIMMANDRAKE_TRACE_PYRE_BLACKRAIN_ASH_PATCH_STALLS_THE_CLOCK | REAL, MOD (Ignition RM_IgnitionMapComponent.ShowAsh under rain) | in work | claim 8801a6d908, notes bf9f254164, 6c57bf6bb4 |

Evidence so far:
- Probe 1 (clock probe in the row, 8c4dda06ee; testq J20261212T054643Z-e73d87 on Steve1): black-rain leg 20-28 ticks/s
  before and after LayAsh, ticks-bound (stepShare 0.97); ShowAsh 1.7-4.0 s per air step (87-95% of DoSingleTick).
  Clear leg 98-180 ticks/s, ShowAsh ~0.05 s per air step. The row read PASS in that run.
- Probe 2 (ShowAsh's callees with call counts, ed51db321b; testq J20261212T065258Z-926472): pending.

Next: read probe 2, fix ShowAsh in Ignition test first, fresh reader, testq at the fix's sha.
