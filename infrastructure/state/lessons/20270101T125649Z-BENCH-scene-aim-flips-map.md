On a save with several maps the scene harness (scene.py) can switch the game to map 0 before its clock runs, so a trial on another map must call jawa/set_current_map before and after each tick step; a context menu opened on the wrong map comes back empty and reads like a missing order.
item: RIMMANDRAKE_FLOWWORKS_WITH_ITS_RIVERS_AND_GIMME_A_HAND_STAND
