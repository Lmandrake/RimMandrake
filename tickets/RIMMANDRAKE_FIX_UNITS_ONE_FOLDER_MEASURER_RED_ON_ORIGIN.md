---
id: RIMMANDRAKE_FIX_UNITS_ONE_FOLDER_MEASURER_RED_ON_ORIGIN
title: "selftest_units_one_folder is red on origin: a failed units measurer reads as an out-of-home count"
project: rimmaster
type: bug
status: open
owner: lukas
created: 2026-12-17T16:32:40-08:00
updated: 2026-12-17T16:32:40-08:00
effort: 30m
source: manual
check: "{\"reason\":\"the acceptance test is the selftest itself\",\"review_by\":\"2026-12-31\",\"type\":\"gap\"}"
---

Measured 2026-12-17 on Archmagi (~/rm/pulse-deploy at aa92b1e1d7, before b3074d60) and on the Desktop: python3 src/RimMandrake/Utils/selftest_units_one_folder.py exits 1 with FAIL 'a measurer that fails is a broken arm, never clean' {'units': '1 unit text(s) out of their one home: units: COULD NOT LOOK: units: OSError: disk gone'}. The test expects a failing measurer to read as a broken arm; the reading now folds it into an out-of-home count. Also on macOS only: selftest_timer_cost.py errors reading /proc/sys/kernel/random/boot_id (Linux-only; green on Archmagi). Acceptance test: python3 src/RimMandrake/Utils/selftest_units_one_folder.py exits 0 on Archmagi.

## Log
- 2026-12-17T16:32 mt-515497/ticket: new (manual)
