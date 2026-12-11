# polish: steering numbers have one home

- src/RimMandrake/rimflow/selftest_steering_retries.py: remove unused local `cfg` dicts in `test_gemini_arch_slots_read_store` (line 119) and `test_gemini_desktop_slots_read_store` (line 132) left after `gemini_slots_full` stopped taking `cfg`.
