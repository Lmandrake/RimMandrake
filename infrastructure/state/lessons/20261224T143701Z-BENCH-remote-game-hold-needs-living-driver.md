A game hold taken over ssh ends when the ssh command ends, because game_lock.py ties the hold to a living process. Keep one process alive on the machine of the game for the whole sitting and name its pid in RM_DRIVER_PID before each claim, run and release.

The holder that an agent starts in the background needs RM_DRIVER_PID=<pid of the living claude process>, or its claim is broken within a second of the grant (ArchSmall, Dec 31 2026).
item: NONE
home: skills/using-stevedesktop
