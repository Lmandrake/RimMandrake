A selftest that starts a real game_lock.py child and takes a game as OWNER on a temp lock reaches launch_behind.pause, and pauses the REAL launch guard of that game unless the child knows that it is a test: put RM_UNDER_SELFTEST=1 in the child's environment (launch_behind then uses a folder of its own).
item: NONE
home: NONE
