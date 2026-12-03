Before you raise a selftest limit that a change crosses, read the boundary page of the code under test: the limit can be a promise of that page (selftest_game_lock's 850 query line events is the one-game-lock page's cap). Re-basing it breaks the promise; reduce the work instead (the fresh reader did so at d985951031 by trimming game_lock.py's query work to 832).
item: RIMMANDRAKE_LAND_SCAN_FIX_BRANCHES_MAC_ONLY_REDS_STOPPED
home: skills/clone-landing-commits/SKILL.md
