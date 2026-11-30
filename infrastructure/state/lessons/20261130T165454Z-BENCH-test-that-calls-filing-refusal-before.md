A test that calls filing_refusal_before_stop.py more than twice in one fixture can pass a planted fault: the hook's MAX_BLOCKS counter (RM_STOP_BLOCKS_DIR) lets the third stop end the run, so a missing block reads as a pass. Clear the counter folder before each hook call in a test (2026-11-30, selftest_order_signals.py).
item: RIMMANDRAKE_ASK_ORDER_AT_FILING_WHEN_FACTS_SUSPECT_ONE
home: NONE
