A live test that saves with a timestamped name must remove its earlier runs' saves, or the game's Saves folder fills unseen: GSS proof_all left 120 RM_gss_* saves (853 MB) on ArchBig by 2026-12-15 (fixed by proof_all.prune_own_saves). Before writing a new timestamped save in a test, add the prune with a strict name pattern; each game has its own Saves folder, so one game's prune cannot touch another's run.
item: RIMMANDRAKE_REPAIR_SHORTEN_AND_CHECK_EVERY_LIVE_TEST_OF_5
home: skills/live-debugging-proof-harness/SKILL.md
