# WB-pipeline-test-lane-20261212-015022 (pipeline:test-lane)

- Member: `STEVE_LANE_MONITOR_PAUSE_FINDINGS` (standing host of SteveDesktop lane pauses). Class: REAL.
- Findings `STEVE_LANE_CANARY_RED_DD1B7F` and `STEVE_LANE_CANARY_RED_6B6374`: HARNESS. Each red canary ran on a game kept
  warm from a Pyrelands ash-fall job (596804, cc9579). Ignition's `ShowAsh` lays `Filth_Ash` on each visibly ashed cell,
  so grass+ash cells near anchor 125,125 were not plant-only. The next cold-start jobs went DONE.
- Fix: `800e82dde0`. `validity._soft_by_cell` reads `group=Plant` and `group=Filth`; a red canary names the commonest
  defs on the occupied cells. Page `design/specs/2026-11-27-canary-plant-only-cell/boundary.md` 0.2.0.
- Tests: `src/RimMandrake/Utils/modcheck/selftest_canary.py` 6 red on the parent, all green after; boundary_check 7 of 7.
- Fresh read: sealed; page PASS; one TEST GAP repaired by the reader (`fd0d037b1d`); validity.py CLEAN.
- Both findings retyped RESOLVED_FIXED. Lane not paused (no paused.json).
- Not tested live: the filth fallback first runs at the next lane canary on a kept game after an ash-fall job.
- State: done; closing.
