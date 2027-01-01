rw_game.sh up started as a background job is refused by the driver lock, because the holder is found through the process tree: run it in the foreground. Never run it while a deploy writes: the game locks the old DLL and the deploy fails on that file.
item: NONE
home: skills/rimworld-load-round
