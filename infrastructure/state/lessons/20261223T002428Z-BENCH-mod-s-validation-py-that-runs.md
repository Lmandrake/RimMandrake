A mod's validation.py that runs every selftest at import, while some selftests import validation, starts itself again without end: on 2026-12-22 one such file filled Guardian's memory in about 6 minutes and froze its Linux. Put the run part under if __name__ == '__main__'.
item: RIMMANDRAKE_FIND_WHY_GUARDIAN_S_LINUX_STOPPED_ANSWERING_AT_3
home: skills/live-debugging-proof-harness
