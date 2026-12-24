rimworld/load_game can fail while the old map still stands; a script that then waits for programState Playing passes at once, and the next save_game writes the old map over the save you meant to load. Read "success": true from load_game before anything else, and stop when it is absent. The same holds for start_debug_game_ready: when it fails, stage nothing. Evidence: WeepingStones_walk_3 was saved over with a map 3,300 ticks older, and one staging ran twice on one map, Steve2 2026-12-23.
item: NONE
home: skills/rimworld-live-review
