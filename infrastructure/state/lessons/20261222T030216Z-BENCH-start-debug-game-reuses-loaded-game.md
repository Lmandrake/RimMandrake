rimworld/start_debug_game_ready returns the game already loaded when one is playable; it does not start a new one. Measured 2026-12-21 on Steve2: called after PYRE_ASH_after was loaded, it returned tick 84,802 and make_site.py added map 2 to that old game. Call rimworld/go_to_main_menu and wait about 20 s first (HanSolo tools/steve/natural_cinder.py).
item: RIMMANDRAKE_RIMMANDRAKE_SEE_PYRELANDS_ASH_BANKS_THROUGH
home: skills/rimbridge
