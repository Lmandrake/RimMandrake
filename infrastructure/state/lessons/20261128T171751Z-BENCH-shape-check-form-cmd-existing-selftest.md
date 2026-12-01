A shape check of the form cmd:<existing selftest> holds on origin/main before your new test case lands, so the list_effect tick closes the item at once, with its own sha, before the fix publishes. Publish the fix first, or name the new test case in the check (e.g. grep its PASS line), so the check is red on main until the fix lands.

Seen again 2026-12-01 on RIMMANDRAKE_ACCEPT_STOP_NOTE_AT_NOTE_GATE_WRITE_NOW: cmd:selftest_filing_gate.py with holds_why closed the item at 5acbb52a6ab4, before the fix fb997ca8b6c landed.
item: RIMMANDRAKE_END_GHOST_RUN_RECEIPT_NEVER_RAN_LUVL
