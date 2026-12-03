# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261203-143014

| ticket | class | outcome | commit |
|---|---|---|---|
| SELFTEST_FIX_FLOWWORKS_PIT_DRAW_CENSUS_KFMH | REAL | fixed; dated wait to 2026-12-04T21:00Z for the nightly's clear reading, then close --ring-class true-reading | eea60b2d9619 (fix), 8b0cd2c0fbaf (red-seen) |

- Cause: Ignition's new draw site Ignition/Source/Game/Comps.cs (RM_CompWindReader.PostDraw tail, 8f08f55301) unclassified in the pit draw census. Classified as realtime gate.
- Fresh read: refused by pipe off mod:FlowWorks; filed RIMMANDRAKE_READ_FIX_EEA60B2D96_WITH_FRESH_EYES.
- State: done for this run.
