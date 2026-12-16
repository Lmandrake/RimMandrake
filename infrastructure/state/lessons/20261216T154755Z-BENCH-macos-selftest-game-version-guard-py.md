On macOS, selftest_game_version_guard.py runs every test but crashes in fake_two_games.World.close (os.listdir('/proc')) and 7 Windows/Linux-only cases FAIL on unchanged origin/main; compare FAIL lists before and after a change instead of reading the exit code (waste read 62, 2026-12-16).
item: RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT
home: NONE
