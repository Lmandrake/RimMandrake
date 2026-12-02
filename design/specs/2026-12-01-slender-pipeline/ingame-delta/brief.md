# In-game delta

Work item `RIMMANDRAKE_FIX_RERUN_RELATION_MODULE_READS_TOUCH_EVERY_CHECK`. Follow the rails in
[the slender plan](../plan.md). Own the relation and judge certificate. Use the clone landing and rimflow
skills. Work offline on SteveDesktop.

1. Capture the check list on the recorded Gimme Some Slack 0.3.0 change. Find which module statements, scene
   reads and certificate checks fan an edit across unrelated rows.
2. Prove with planted edits that a shared scene file carries its unaffected check, a reached helper still reruns
   its check, and an unreadable check reruns on its own. Keep first-version coverage.
3. Compare the actual 0.3.0 check plan and show why each remaining check runs. Keep valid failures and missing
   evidence in the plan. Ask Gemini for one blind read beside the work.
4. Land by explicit path and record the commits in the job progress file and rimflow.

## Rule text owed

When a test file defines several checks, read the selected check and the code it reaches before discarding an
earlier run or a red-seen record. If the check's code cannot be traced, rerun that check. Shared setup that
affects the check still counts as a touch.
