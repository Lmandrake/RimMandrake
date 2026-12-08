Own the whole RimMandrake ticket RIMMANDRAKE_LIST_PIPELINE_PARAMETERS_BY_HOW_WELL_KNOWN in {clone}.
List every parameter that controls pipeline behaviour (limits, lines, counts, spacings, rungs, orders, switches), with its value, its file, the evidence behind the value, and one of three marks: deeply known, known, poorly known and likely to need tuning. Outcome: the page design/specs/2026-12-07-one-decider/parameters.md.
Outcome check: path-has:design/specs/2026-12-07-one-decider/parameters.md::## Poorly known, likely to need tuning.

Write one page, design/specs/2026-12-07-one-decider/parameters.md: the parameters that control pipeline behaviour. You change no code and no value.

What counts as a parameter: a number or a choice that changes what the pipeline does without a code change in logic. Examples: a load line of a machine, the disk floor, a leave line of an account, a stage ceiling, a spend cap, a count of tries or looks, a limit of time on a command, a probe spacing, a size of a bundle, a count of slots or clones, the 20 minutes of the away clock, the rung of a model and its start effort, an order of providers, a threshold of 20 ended jobs for a rate, an on/off setting.

Where to look: the control store (`./pipe settings`, `./pipe show`), the account plan (`./acct plan`, `./acct status`), `src/RimMandrake/rimflow/effort.py`, `list_dispatch.json`, `handoff_routes.json`, the JSON files under `src/RimMandrake/Utils/pipeline_tests.d/`, the LIMITS part of each `boundary.md` under `design/specs/`, and constants in capitals in `src/RimMandrake/rimflow/*.py` and `src/RimMandrake/Utils/*.py`. Read `CLAUDE.md` §No limit without the danger it guards.

For each parameter give one table row: its name; its value now; the file and the line, or the setting key; what it controls in one sentence; the danger it guards, if the code or a page names one; the evidence behind the value (a measurement with its date, a ruling of the user with its date, or "a guess"); and one of three marks.
- Deeply known: the value rests on repeated measurement, and a change of it has a known effect.
- Known: the value has one measurement or a ruling behind it, and it has not caused a failure.
- Poorly known, likely to need tuning: the value is a guess, or it has caused a failure, or nothing measures its effect.

Put the page in three parts with these exact headings: `## Deeply known`, `## Known`, `## Poorly known, likely to need tuning`. In the third part add two columns: the reading that would show the value is wrong, and the range worth trying in the router simulation (`src/RimMandrake/rimflow/router_sim.py`).

Rules. Never write a value from memory or from a document when the code or the store can be read: read it, and say where. A value that you could not read is `COULD NOT LOOK`, with the reason. Two parameters that should be one (the same limit written in two files) get a line in a last part, `## The same value in two places`. Count the rows of each part at the end of the page. Do not judge whether a value is right; mark how well it is known.

End with the result block of design/specs/2026-12-07-one-decider/result_template.md (lines that do not apply read none). Land the page with ./publish and close the ticket with the sha. Ledger acts carry --per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM --why "Conductor: the parameter list, the user's order of 2026-12-07".


Cite every outside output file by absolute path in backticks in your final result. For Gemini put those paths in DONE.md as well.

Before starting another unit of work or publishing, read any stop order with `python3 src/RimMandrake/rimflow/control.py hook` and follow the order it prints.

Follow the Work Desktop worker's rules. The worker writes the job's progress and DONE.md into its inbox folder. Leave ledger writes and closure to Archmagi.
