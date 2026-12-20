# WB-machine-Archmagi-20261219-234855 (machine:Archmagi): state

## LIVE_RESTORE_UNITS_5B47353D: REAL, fixed, closed at 8ce9c8c6d5 (live unit=rm-deadman.timer, reading ops_watch/units.json)
- The 2026-12-19 23:48Z ring (65 unit texts) was a race. 05901b197b changed every unit template. The Dispatch tick moved
  the dispatch clone at 15:47:52 PST, and rm-deadman read it at 15:48:24. rm-deploy-update (every 10 min) had not yet installed.
- bfab975b93 + faca3fd749: the units arm waits two deployer periods on a just-landed text (the fresh reader repaired a
  test gap in 6c5178bd33).
- 91b1269e83: the deadman sweep gives one verdict per item. At 16:03 PST the pass exited 1 because it wrote kept twice
  for this item, which holds two promises. The fresh read was not owed: both files were FLAGGED earlier.
- 8ce9c8c6d5: ops_clocks check prints a NOTE when its clone is not at the deploy's commit (the reader repaired a test gap
  in 016b080455).
- Live: at 16:13 the 65-unit change landed again. At 16:18 the deadman read 65 waiting, status ok, exit 0, and filed no
  ticket. At 16:22 deploy-update wrote 65. ops_clocks check now reads 0 problems.
