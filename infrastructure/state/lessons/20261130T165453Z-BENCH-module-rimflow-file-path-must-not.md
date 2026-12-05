A module on the rimflow file path must not import from src/RimMandrake/Utils at module level: selftest_true_reading_ring.py copies only rimflow/ (and two Utils files) into a temp tree, and every filing there failed with an ImportError (order_signals.py importing time_budget, 2026-11-30). Import a Utils module inside the function that needs it.

Seen again 2026-12-04: tests_name_their_part.py (loaded by cli._test_scope) imported Utils/time_budget.py at module level in 9b620b5430c, and selftest_live_gate, selftest_repeat_guard and selftest_true_reading_ring went red at the tip check (repaired by b5b03483a86, which copies time_budget.py into their trees). The publish door did not select them: cli.py loads the module only inside a function.
item: RIMMANDRAKE_ASK_ORDER_AT_FILING_WHEN_FACTS_SUSPECT_ONE
home: skills/using-rimflow
