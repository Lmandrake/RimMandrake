rimworld/start_debug_game_ready waits its whole time limit when a game is still loaded: call rimworld/go_to_main_menu first when rimworld/get_game_info reads status game_loaded. get_game_info has no 'success' key, so a test on 'success' skips the menu call without a word.
item: RIMMANDRAKE_PLAY_ALL_FINISHED_MODS_TOGETHER_ON_IDLE_GAMES
