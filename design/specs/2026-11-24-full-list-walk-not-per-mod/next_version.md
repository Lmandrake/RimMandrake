# Next version beside design/specs/2026-11-24-full-list-walk-not-per-mod/boundary.md

- `needs()` does not read `LoadFolders.xml` `IfModActive` (src/RimStarWars/DesertVehicleReskin and JawaIonWeapons use it), so a folder that loads only beside another mod is not read as a need. Neither mod has a small list yet (fresh read, WB-pipeline-read-utils-20261128-214156).
