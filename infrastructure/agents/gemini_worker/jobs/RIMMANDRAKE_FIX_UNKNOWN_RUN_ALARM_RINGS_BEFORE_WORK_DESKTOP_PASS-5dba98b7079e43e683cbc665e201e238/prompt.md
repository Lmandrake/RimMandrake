Own the whole RimMandrake ticket RIMMANDRAKE_FIX_UNKNOWN_RUN_ALARM_RINGS_BEFORE_WORK_DESKTOP_PASS in {clone}.
The unknown_run alarm for a whole job sent to the Work Desktop rings before the worker can have seen the send: measured 2026-12-08, the job RIMMANDRAKE_RECORD_ROUTER_REASON_IN_JOURNAL_NOT_PROGRAM_LAUNCH reached origin/main at 12:13 PM PST and the alarm REFUSAL_NOTHING_COULD_EVER_PASS (family unknown_run, 'no sign of life') rang at 12:21 PM PST, 8 min later; the worker's passes that day were 15 to 60 min apart (advertise commits 10:30, 10:45, 11:02, 11:24, 12:00) and its last pass was 11:59 AM. Wanted: for a Work Desktop job with no receipt, the watcher reads the worker's last pass (STATUS.md or the newest advertise commit) and rings only after a pass later than the send went by with no receipt, or after 10 times the longest measured gap between passes. Acceptance test: a selftest with a fake origin: send at t, last worker pass before t, read at t plus 8 min: red today (the alarm row is raised), green after (no row); with a pass after t and no receipt the row is raised
Outcome check: use the evidence the item asks for.



Cite every outside output file by absolute path in backticks in your final result. For Gemini put those paths in DONE.md as well.

Before starting another unit of work or publishing, read any stop order with `python3 src/RimMandrake/rimflow/control.py hook` and follow the order it prints.

Write your final result in the form of `design/specs/2026-12-07-one-decider/result_template.md` as `{job}/RESULT.md` (and copy it into `{job}/DONE.md` for Gemini) and as your final message. Before you end, check it with `python3 src/RimMandrake/rimflow/job_result.py check {job}/RESULT.md` (and `python3 src/RimMandrake/rimflow/job_result.py check {job}/DONE.md` for Gemini) and repair any missing, malformed, or binding-language fault.

Follow the Work Desktop worker's rules. The worker writes the job's progress and DONE.md into its inbox folder. Leave ledger writes and closure to Archmagi.
