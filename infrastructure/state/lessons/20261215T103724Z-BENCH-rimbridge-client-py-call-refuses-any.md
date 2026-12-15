rimbridge_client.py --call refuses any tool it does not judge read-only (jawa/mod_settings_field get included) unless --yes-i-know-this-is-live is passed, and prints REFUSING instead of a reply; a grep for the value then returns empty, which reads like an empty setting. Check the output for REFUSING before trusting an empty read (Steve1 2026-12-15: three fire settings 'read' as empty).
item: RIMMANDRAKE_REPAIR_SHORTEN_AND_CHECK_EVERY_LIVE_TEST_OF_2
home: skills/rimbridge
