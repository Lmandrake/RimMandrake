A test fixture that writes pid 0 for a dead process makes the process read as alive: kill -0 0 (and os.kill(0, 0)) signals the caller's own process group and succeeds. Give the fixture a pid above the machine's pid_max, such as 999999999. Seen in HanSolo harness/selftest_run_model.py, where a loop.json with pid 0 made the tile guard take a dead run for a live one.
item: RIMMANDRAKE_TAKE_THE_HANSOLO_WINDOW_OUT_OF_THE_FLEET_LAUNCH
home: skills/confident-wrong-numbers
