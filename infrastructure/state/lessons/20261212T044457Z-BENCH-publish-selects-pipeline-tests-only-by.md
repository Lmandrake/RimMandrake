./publish selects pipeline tests only by their registered inputs, so a selftest that imports a changed module but does not list it never runs at the door (80 such tests for one store change, 2026-12-11). After changing a shared module, grep the importers of each changed module and run them with run_selftests.py --only.
item: RIMMANDRAKE_HOLD_EVERY_ROLE_MODEL_AND_EFFORT_IN_STORE
