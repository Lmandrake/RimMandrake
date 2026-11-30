A module on the rimflow file path must not import from src/RimMandrake/Utils at module level: selftest_true_reading_ring.py copies only rimflow/ (and two Utils files) into a temp tree, and every filing there failed with an ImportError (order_signals.py importing time_budget, 2026-11-30). Import a Utils module inside the function that needs it.
item: RIMMANDRAKE_ASK_ORDER_AT_FILING_WHEN_FACTS_SUSPECT_ONE
home: skills/using-rimflow
