A test that drives seat_restart.cmd_wake --full on a throwaway clone still reads the live clone: handoff.py takes ROOT/HANDOFFS from its own file path, and said.py takes its record and spool from RM_SAID_REPO/RM_SAID_SPOOL (default: its own path and the agent-storage spool). Setting CLAUDE_PROJECT_DIR and a schedule clone does not redirect them. In wake_his_words_accept.py this cost a 9.6 s git log over 89,549 commits per landing run. Point handoff.ROOT/HANDOFFS and RM_SAID_REPO/RM_SAID_SPOOL at the temp clone.
item: NONE
home: NONE
