game_lock.py claim ArchBig succeeds on a game that query shows 'kept for <Mod>'s visit until <time>', but maturation.py game-repair then refuses the deploy as a wait; a run that claims a kept game blocks the reserving run for nothing. Read query for 'kept for' before claiming, and release at once if the deploy refuses.
item: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_TWO_LIVE_PASS
