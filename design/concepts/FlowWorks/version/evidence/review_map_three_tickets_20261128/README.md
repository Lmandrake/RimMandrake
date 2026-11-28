# RIMMANDRAKE_FIX_FLOWWORKS_REVIEW_MAP_THREE_TICKETS_ONE_TOOL, live readings 2026-11-28 (ArchBig, tier flowworks_list)

- `review_map_build_before.txt`: `review_map.py --build --fresh-map` on the parent: gallery 90/91; stations 67 and 68 hose lays
  refused "no room for the straight lead-out" (the reels faced East into the maze's inner wall); station 62 built the deleted
  `RM_PipeAdapter_Propane`. Stations 35/36 read "Ladder up"/"Ladder down" as set (no ladder note).
- Experiment (no file): the station-67 reel rebuilt facing West laid with `layOk:true`, through the 1-square door as well.
- `review_map_build_after.txt`, `review_map_verify_after.json`: the fix, fresh map: visuals 39/39, gallery 91/91, no hose lay refused.
- `owner_review_stage_gates_shallows_access.txt` (`--only gates,shallows,bars_access --any-biome`; quicktest biome RM_TheRot):
  each shut sluice reads water m [0.5, 0.2] after one pulse; the held-open sluice reads open=True; the 0.2 m strip reads 0.20 m
  (400 L) on all five squares. Station numbers there are of the partial run (`--only`).
- `owner_review_stage_access_after.txt`, `bars_access_after.png`: station 47 (6 in the partial run) is a whole pit under planks,
  which draws as plain ground by design; its new twin (48; 7 there) keeps one square open and the planks show.
