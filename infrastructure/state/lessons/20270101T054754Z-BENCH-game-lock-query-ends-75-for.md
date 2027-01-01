game_lock.py query ends 75 when the game is held, also when you are the holder. Under set -e, Q=$(game_lock.py query X) ends your script silently, and under pipefail query | grep -q reads false. Write Q=$(... || true) and test the text, or use the ours verb. And let the claim gate the write that follows it (claim && write): a compound command that ignored a refused claim wrote another game's mod list on 2026-12-31.
item: NONE
home: skills/rimworld-deploy
