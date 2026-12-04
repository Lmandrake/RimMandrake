A script nested under two driver locks (game_lock.py run Steve1 -- game_lock.py run Steve2 -- CMD) drives only the inner game: game_lock run aims CMD's environment at the game it holds (RM_GAME_INSTANCE, GABP_*, RM_GAME_LOGDIR), so every step of a two-game proof went to Steve2 and Steve1 never started (SteveDesktop, 2026-12-04). Run each game's steps under its own game_lock run, one phase at a time; a game stays up when its lock is released.
item: RIMMANDRAKE_RESTORE_SECOND_STEVE_GAME_ON_ONE_SEVEN_LOGS_COLLIDE
home: skills/rimbridge/SKILL.md
