## spec
Filed by the findings judge on 2026-12-10 from finding FLOWWORKS_L4_SITE_READY_FAILS_ECD67D.

SteveDesktop filler job J20261210T142358Z-ecd67d (2026-12-10T14:31:36Z): the FlowWorks chain core_live_rows failed its
row L4_site_ready with `[SITE] painted_readback`. The cells (220,9), (220,8), (220,7) and (220,6) of the scene
E5_sink_off read `terrain 'Bridge'` after the site painted them Soil. The run then stopped (row ABORT, "site readback"),
so no core_live_rows row measured in that run.

Code: `src/RimMandrake/FlowWorks/northstar/validation_v2.py`, the site build near line 1583: `jawa/clear_area` on each
rect, then `jawa/set_terrain_batch` Soil, then a readback of every SCENES cell.

Cause: not read yet. A guess (about 50%): a vanilla bridge stayed on the reused SteveDesktop map in a layer that
`clear_area` and `set_terrain_batch` do not reset. First step: read what those cells hold on a Steve game (terrain and
any foundation layer) and find where the Bridge came from.

This is a different cause from the out-of-sync start that RIMMANDRAKE_REPAIR_FLOWWORKS_HARNESS_SEVEN_RED_OR_BLIND_ROWS
owns.

Acceptance test: the same chain re-run on SteveDesktop (`python3 src/RimMandrake/Utils/testq/testq.py submit FlowWorks
--chains core_live_rows ...`) reads L4_site_ready PASS and does not ABORT; plus an offline MockBridge case in
validation_v2.py where a scene cell holds Bridge before the site build, red before the fix and green after.
