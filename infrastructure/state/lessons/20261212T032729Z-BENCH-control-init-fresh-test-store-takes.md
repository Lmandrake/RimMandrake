control.init() on a fresh test store takes 5.5 s alone but over 120 s inside a 6-worker run_selftests.py sweep (2026-12-11, SteveDesktop): a selftest that inits its own RM_CONTROL_DB needs a child timeout sized to the loaded sweep (10x), or it fails as TimeoutExpired while the code is fine.
item: RIMMANDRAKE_CLASS_EACH_OWED_LINE_OR_NAME_ITS_WAKING_PROGRAM
