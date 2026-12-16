A selftest that reads the control store (selftest_bundle_hold.py) fails on unchanged origin/main when RM_CONTROL_DB points at a store restored from acts.jsonl: the restore carries the live claude pause, so hold cases read 'off' (9 FAIL on 2026-12-16). Run such selftests with RM_CONTROL_DB unset, or treat the failures as environment, not the file.
item: RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT
home: NONE
