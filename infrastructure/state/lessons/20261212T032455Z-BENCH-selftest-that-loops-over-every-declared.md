A selftest that loops over every declared store setting and proves each one reaches its reader by name (selftest_steering_rest.policy_test: set it, read TP.param) proves only the plumbing: it stayed green while 6 testing.* settings had no program consuming them. A knob is wired only when a non-test program decides something from it; selftest_store_keys_have_readers.py checks that.
item: RIMMANDRAKE_WIRE_UNREAD_STORE_KEYS_AND_AWAY_HOOK
home: skills/using-rimflow
