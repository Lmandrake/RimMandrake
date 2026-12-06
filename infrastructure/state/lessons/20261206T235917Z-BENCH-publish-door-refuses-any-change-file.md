The publish door refuses any change to a file inside the import closure of a pipeline test that is already red on main (publish.py changed_red_input via door_inputs, ~541 files for rimflow/selftest_control.py, which includes Utils/selftest_settings_screens.py). When a mod fix only needs to touch such a shared test as a pin, place the change so the pin does not move (e.g. an existing settings group) rather than wait for the unrelated red to clear.
item: RIMMANDRAKE_JUDGE_PYRELANDS_BLIND_CYCLE_ONE_TESTS_RUN_TWO
home: skills/clone-landing-commits/SKILL.md
