OVERLAY_NOT_CLEAN that survives a game restart is the deviation journal on disk (<SaveData>/JawaBench/deviation-journal.jsonl), not the in-process taint: Receipt() calls any prior journal unclean. Read it with jawa/mod_settings_field action=deviations (priorJournal). Until 02c44df513 every legacy mod_settings_field set and restore left rows there (1067 on ArchBig 2026-12-15). Settle by reading every target back at its first before, then remove the file and restart.
item: RIMMANDRAKE_REPAIR_SHORTEN_AND_CHECK_EVERY_LIVE_TEST_OF
home: skills/rimbridge/SKILL.md
