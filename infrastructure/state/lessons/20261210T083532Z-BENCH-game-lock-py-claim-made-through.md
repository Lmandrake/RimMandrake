A game_lock.py claim made through a one-shot ssh command to Archmagi records the ssh process as the holder, so the lock reads FREE as soon as that ssh exits and another run may take the game mid-work. Hold a game from another machine with 'game_lock.py run <Game> --for ... -- <cmd>' inside one ssh call, which holds the lock for the command's life.
item: OPS_RIMWORLD_VERSION_OFF_RESTORE_WZOJ
home: skills/rimbridge
