# WB-item-RIMMANDRAKE-REPAIR-FLOWWORKS-SITE-READBACK-BRIDGE-TERRAIN-ABORTS-RUN-20261212-033757

State: done. 1 member, 1 closed.

- `RIMMANDRAKE_REPAIR_FLOWWORKS_SITE_READBACK_BRIDGE_TERRAIN_ABORTS_RUN`: class REAL (HARNESS). Vanilla Bridge is a
  1.6 foundation-layer TerrainDef (isFoundation), read by TerrainAt before the top grid; the FlowWorks site
  (validation_v2.py phase_site) painted Soil and WaterShallow on the top layer only. The failing job ran --fresh-map,
  so map generation laid the Bridge (the filing's reused-map guess is refuted). Shaped (`cmd:python3
  src/RimMandrake/FlowWorks/selftest_flowworks_site_strips_foundation.py`, RED before the fix with the live signature).
  Fixed at eb51fd03498d (clearOverlays=True on both site paints; MockBridge models the foundation grid, fault
  bridge_on_scene). Fresh read: validation_v2.py no finding; selftest TEST GAP repaired by the reader at 6f71496fa88.
  Live: SteveDesktop testq J20261212T035635Z-5bc430 at runner eb51fd0349: L4_site_ready PASS, no ABORT, 57 PASS / 5
  FAIL (the 5 are MOD rows E4_engine_on_scheduled, E6n_rain_toggle_off, E7a_fillin_displaces, E7b_overflow_sanctioned,
  E6_rain_fills_unroofed: failing before this change, with their own filler-monitor findings).

Next: nothing in this bundle.
