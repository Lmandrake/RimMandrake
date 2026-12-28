wait_lock.sh run in the background ends with exit code 0 when its 50 minutes are over with no game won, because the shell's last command is an echo. Before you touch the game, read the script's own code (0 = won, 124 = time over and the place in line is kept, 75 = not yours) or ask 'game_lock.py ours <Game>'. A lander took the finished background task for a won game.
distinct: that one is about a hold lost with its ssh command; this one is about reading a waiter's end as a win

Corrected 2026-12-28 (crystallize 2026W53): `game_lock.py ours` is no verb. Ask `python3 src/RimMandrake/rimflow/game_lock.py mine <Game>`: exit 0 this process drives the game, 1 it does not, 2 could not look.
item: NONE
home: skills/rimbridge
