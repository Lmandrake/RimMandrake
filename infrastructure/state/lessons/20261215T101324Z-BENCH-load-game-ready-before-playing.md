rimworld/load_game_ready can return while rimworld/get_game_info still reads programState MapInitializing and jawa/map_info reads tile -1; a clock advance then is refused. Poll get_game_info until programState reads Playing and map_info's tile equals the loaded map's tile (DirectSun standing maps, Steve2 2026-12-15).
item: RIMMANDRAKE_REPAIR_SHORTEN_AND_CHECK_EVERY_LIVE_TEST_OF_3
home: skills/rimbridge
