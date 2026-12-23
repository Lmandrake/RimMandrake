TaskStop on a background xargs batch of selftests leaves the tests' own process groups alive: list processes whose cwd is your clone and end that group by its pgid, then count again.
home: NONE
