# WB-cause-RIMMANDRAKE-LAND-FIVE-OUTSIDE-REVIEW-BRANCHES-DOOR-FIX-FIRST-20261203-191033

## Group 1: RIMMANDRAKE_LAND_FLOWWORKS_DIRTY_SCAN_HOUR_17_WHEN_IT_ADVANCES

- State: LEFT OPEN, blocked on RIMMANDRAKE_START_FLOWWORKS_ZERO_TWO_WHEN_SLACK_ZERO_THREE_IS_DONE.
- Check: `outside_review_lander.py plan` lists dirty-scan-hour-17 (1a2eaeef528c) as waits. The check was seen red (rc=1) on 2026-12-03.
- FlowWorks is OFF by pipe (ct_000395). No code changed and nothing landed.
- The branch is not FlowWorks-only: 41 of its 112 files are offline scripts of about 30 other mods.
- Split: part 1 is the lander check. Part 2 is routed to the Conductor: class the dirty-scan offline-script fixes as pipeline work, or split the branch per mod.
