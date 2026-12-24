A script that finds an earlier command in this session's transcript by a text and runs it again must not hold that text itself: the newest match is the script's own command, so it starts itself without end (500 processes, the session's memory limit hit, 2026-12-24). Match by the tool call's id or skip the newest call, and never run what was found without printing it first. To stop such a chain, SIGSTOP every copy first and SIGKILL after: killing parents alone leaves 'python3 -' children that start new ones.
item: NONE
home: NONE
