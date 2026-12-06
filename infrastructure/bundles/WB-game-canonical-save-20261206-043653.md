# WB-game-canonical-save-20261206-043653

State: done for this run. 1 member, 0 closed, 1 waiting on the Conductor.

- `RIMMANDRAKE_REPAIR_THREE_CONTENT_REDS_WITHOUT_WRECKED_MACHINES`: shaped (3 parts, 7af9c885e0). Two reds repaired at
  9613b32cf8, with the fresh reader's repair at 59fecd5b05 (3 files flagged; no third read):
  - geo_landmarks: 2 rows named the dropped `BIOME_STONES_DESIGN_BASALT_JOINS_THE_BAND`. `owed_item` may now name a
    standing ruling (`rule:<path>::<text>`); the rows name biome_rulings.md §Each biome names its stones.
  - biome_world_switch_check: retired `RUT_Cauldron`/`RUT_TheForge` made a conflict on hashes 3765/56104, which
    ArchBig's dump names `RM_RustCathedral`/`RM_FloodedCanyon`. The canonical save read UNMEASURED. It now reads PASS,
    and the probe on the pre-switch draft save still FAILs.
  - Both selftests pass on Archmagi (scratch clone with ArchBig's DefDump and Saves). On SteveDesktop all three read
    UNMEASURED by the runner's phrase. Before the fix, these tests crashed or read FAIL on SteveDesktop.
  - Open: `selftest_vre_xeno_mods_retired.py` is red on ArchBig, and the reading is true. The canonical start save
    holds the empty `VREArchon.GameComponent_TranscendentPawns`. The ticket forbids a save edit, so the part is routed
    to the Conductor, with a dated wait to 2026-12-09.
- Lesson filed: infrastructure/state/lessons/20261206T053354Z-BENCH-rimflow-shape-runs-each-part-s.md

Next: the Conductor's answer on the save element, then a rerun of the vre test on ArchBig, then the close.
