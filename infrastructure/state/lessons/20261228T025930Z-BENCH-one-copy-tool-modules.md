A process that drives a game with HanSolo's frozen tools (HANSOLO_RM_TOOLS) must take every helper module (game_lock, game_instance, rimbridge_client) from that folder. With this clone's Utils also on sys.path the first import wins and two versions mix in one process, without an error.
item: RIMMANDRAKE_PLAY_ALL_FINISHED_MODS_TOGETHER_ON_IDLE_GAMES
home: skills/rimbridge
