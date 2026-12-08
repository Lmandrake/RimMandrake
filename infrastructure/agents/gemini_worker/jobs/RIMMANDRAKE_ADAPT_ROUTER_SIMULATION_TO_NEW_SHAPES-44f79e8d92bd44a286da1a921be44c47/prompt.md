Own the whole RimMandrake ticket RIMMANDRAKE_ADAPT_ROUTER_SIMULATION_TO_NEW_SHAPES in {clone}.
Adapt the router simulation to the bound lanes, the hand-off record from facts and the climb, with one day command that compares two settings. Acceptance test: src/RimMandrake/rimflow/selftest_accept_router_sim_shapes.py (design/specs/2026-12-07-one-decider/tickets.md, the section of this id).
Outcome check: cmd:test -f src/RimMandrake/rimflow/selftest_accept_router_sim_shapes.py && python3 src/RimMandrake/rimflow/selftest_accept_router_sim_shapes.py.

You build one ticket of the one-decider plan. Read these three things before any code, in this order. 1) design/specs/2026-12-07-one-decider/tickets.md: the part 'Rules for every ticket', then the section 'RIMMANDRAKE_ADAPT_ROUTER_SIMULATION_TO_NEW_SHAPES'. That section is your whole scope. 2) design/specs/2026-12-07-one-decider/result_template.md: the form of your result. 3) design/specs/2026-12-07-one-decider/design.md sections 3 to 9 only, for the words; ignore sections 10 to 16 and codex_review.md. Write the acceptance test src/RimMandrake/rimflow/selftest_accept_router_sim_shapes.py first, with every scenario of your section, and see it fail. Then write one unit test for each promise of your section, each with the name of its promise, and see each fail. Then write the code. Where the code differs from what the section says, follow the code and say so on the line DIFFERENT FROM THE TICKET. Other jobs of this page run now in other clones; change only the files that your section names, and let ./publish rebase. End with the result block of result_template.md as RESULT.md in your job folder, in DONE.md, and as your final message. Ledger acts carry --per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM --why "Conductor: build the one-decider plan, the user's order of 2026-12-07".


Cite every outside output file by absolute path in backticks in your final result. For Gemini put those paths in DONE.md as well.

Before starting another unit of work or publishing, read any stop order with `python3 src/RimMandrake/rimflow/control.py hook` and follow the order it prints.

Follow the Work Desktop worker's rules. The worker writes the job's progress and DONE.md into its inbox folder. Leave ledger writes and closure to Archmagi.
