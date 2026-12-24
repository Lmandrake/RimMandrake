A game hold taken over ssh ends when the ssh command ends, because game_lock.py ties the hold to a living process. Keep one process alive on the machine of the game for the whole sitting and name its pid in RM_DRIVER_PID before each claim, run and release.
item: NONE
home: skills/using-stevedesktop
