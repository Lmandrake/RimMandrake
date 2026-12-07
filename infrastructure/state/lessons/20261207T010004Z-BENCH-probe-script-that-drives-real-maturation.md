A probe script that drives the real maturation tick on the selftest_maturation fixtures must be named selftest_*.py: control.init seeds the frozen settings only in a test process, so any other name dies at load_cfg with SettingMissing mod_pipeline.enabled. Also, fx cannot_start for AUT.resolve is fn(item_id), not a factory: a factory makes every road-back item read 'cannot start'.
item: RIMMANDRAKE_FIX_ALARM_CLOSE_WAITS_FOR_CLEAR_NOT_CONDUCTOR
home: skills/live-debugging-proof-harness
