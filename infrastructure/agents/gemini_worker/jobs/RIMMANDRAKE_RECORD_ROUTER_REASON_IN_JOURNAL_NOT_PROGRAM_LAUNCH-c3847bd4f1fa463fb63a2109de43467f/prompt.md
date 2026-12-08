Own the whole RimMandrake ticket RIMMANDRAKE_RECORD_ROUTER_REASON_IN_JOURNAL_NOT_PROGRAM_LAUNCH in {clone}.
The route journal records the work router's reason for each Claude run that the Workshop Pipeline starts: today the field why_chosen of such a start says only 'program launch (list_dispatch)', so nobody can read why the router chose Claude (measured 2026-12-08: RIMMANDRAKE_FIX_LOOK_SCOPING_UNTOUCHED_PASSED_ITEMS went to Claude Sonnet on SteveDesktop at 7:57 AM PST with Gemini preferred, and the journal names no reason). Wanted: detached_helper's journal start line for a list_dispatch launch carries the router's own plan reason for that ticket (the text the plan prints as its why). Acceptance test: a selftest of route_journal and the list_dispatch launch path with a fake launcher: red today (why_chosen equals 'program launch (list_dispatch)'), green after (why_chosen holds the plan's reason text for that ticket); a hand launch and a direct line keep their own text
Outcome check: use the evidence the item asks for.



Cite every outside output file by absolute path in backticks in your final result. For Gemini put those paths in DONE.md as well.

Before starting another unit of work or publishing, read any stop order with `python3 src/RimMandrake/rimflow/control.py hook` and follow the order it prints.

Write your final result in the form of `design/specs/2026-12-07-one-decider/result_template.md` as `{job}/RESULT.md` (and copy it into `{job}/DONE.md` for Gemini) and as your final message. Before you end, check it with `python3 src/RimMandrake/rimflow/job_result.py check {job}/RESULT.md` (and `python3 src/RimMandrake/rimflow/job_result.py check {job}/DONE.md` for Gemini) and repair any missing, malformed, or binding-language fault.

Follow the Work Desktop worker's rules. The worker writes the job's progress and DONE.md into its inbox folder. Leave ledger writes and closure to Archmagi.

Operational numbers live in the control store. Before using a context, retry, judge or presence limit, read its current value with `./pipe settings <setting-name>`. The names and commands are in `design/specs/2026-12-08-steering-numbers/inventory.md`. Use the store value; the inventory records earlier values. Never copy a spend figure into a brief.
