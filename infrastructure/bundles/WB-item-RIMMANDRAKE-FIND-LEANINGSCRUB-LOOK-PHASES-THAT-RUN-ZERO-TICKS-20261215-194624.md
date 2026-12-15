# WB-item-RIMMANDRAKE-FIND-LEANINGSCRUB-LOOK-PHASES-THAT-RUN-ZERO-TICKS-20261215-194624 (mod:LeaningScrub, saved-family look)

Unit: rm-detached-bench-rimmandrake-find-leaningscrub-look-phase-1797364072, seat BENCH, Archmagi (evidence read on SteveDesktop over ssh). Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_FIND_LEANINGSCRUB_LOOK_PHASES_THAT_RUN_ZERO_TICKS | REAL (an investigation) | closed at 3dcdf45e1c | 3dcdf45e1c (walk record corrected, replay check), c78b53132e (fresh-reader repair), 2b099c0e97 (lesson) | none run: LeaningScrub is OFF (act ct_001027) and card_look is OFF (act ct_001040) |

Group 1 (one cause): the 0-tick captures of fire_accountability and sweetline_economy in the walk of 2026-12-15 are each scene's
first epoch. That epoch is an instant act closed at its own tick by a save and reload: the first positive property `Take`
(`fire_family_range.PropertyPort`), and the landmark gizmo read (`sweetline_range._landmark`). The holds refused the
judge start of that first seal, `SavedFamilyHooks` latched `HookBlocked`, and the read ended before every epoch that
plays the clock. Readings: SteveDesktop `D:\ClaudeWork\rimmandrake\testpilot_LEANINGSCRUB_WALK\cap\fire_accountability\hook_state.json`
(group fire.property, runs [], tick 28250) and `...\cap\sweetline_economy3\hook_state.json` (group sweetline.landmark, runs [], tick 23251).
Check: `python3 design/RimMandrake/scene_walk_LeaningScrub_2026-12-15/epoch_replay.py` prints MET (unheld: 3 seals of
0, 60 and 0 ticks; held: 1 refused judge, clock unmoved). Two planted faults read UNMET.

Context after group 1: `work_bundle.py context` was not run before this line; the run ends here.
Not covered: home_routes_expedition's 96-tick phase; the live behaviour of an unheld look (it needs the two holds lifted).
