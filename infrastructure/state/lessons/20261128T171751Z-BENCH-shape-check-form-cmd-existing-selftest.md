A shape check of the form cmd:<existing selftest> holds on origin/main before your new test case lands, so the list_effect tick closes the item at once, with its own sha, before the fix publishes. Publish the fix first, or name the new test case in the check (e.g. grep its PASS line), so the check is red on main until the fix lands.
item: RIMMANDRAKE_END_GHOST_RUN_RECEIPT_NEVER_RAN_LUVL
