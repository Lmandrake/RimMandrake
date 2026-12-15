From WSL on SteveDesktop, an env var set for python.exe (RM_ALLOW_CONCURRENT_BRIDGE=1) does not reach the Windows process unless it is also listed in WSLENV; without it a fixture reload right after a check is refused 'another bridge client is active' and every later check of the batch runs on the map the last check left (Steve1 2026-12-14, 17 checks on a dirty map). Pass VAR=1 WSLENV="${WSLENV:+$WSLENV:}VAR", and stop a batch whose reload exits non-zero.
item: RIMMANDRAKE_REPAIR_SHORTEN_AND_CHECK_EVERY_LIVE_TEST_OF_2
home: skills/using-stevedesktop
