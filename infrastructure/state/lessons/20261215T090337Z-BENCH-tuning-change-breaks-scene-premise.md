A tuning change in a mod can void a scene's premise without touching the scene: Ignition raised campfire smoke 0.30 to 0.95 (e18047bb2f) and sc_shelter's 'dirtier hearth' (one tar fixture of 0.6) read cleaner than the campfire, so the check read UNMEASURED for days. When a scene compares against a tuned value, derive the scene number from that value and add an offline selftest that parses the tuned value (selftest_shelter_dirtier_hearth.py).
item: RIMMANDRAKE_NIGHT_ORDER_OF_2026_12_14_LAUNCH_THE_IGNITION
home: skills/live-debugging-proof-harness
