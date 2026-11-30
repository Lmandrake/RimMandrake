Inside an open scene session, jawa/mod_settings_field refuses a set that names no driver (NOT_THE_DRIVER, deviation record), and s.raw does not read the reply: a scene that writes settings must pass driver=s.id and check success, or it reads a game it never set (ExplosiveKnockback 0.2.0 visit 1: carried-thing and show-switch scenes). A standalone write outside any session leaves a 'standalone' record that refuses every later session's writes until jawa/mod_settings_field action=revert.

Other ways to set a mod setting for a scene, when driver=s.id is not the route:
- Filed 2026-11-26 (OILGAS_BUILDABILITY_EXCISE_FOUND_NOT_FORGED): inside a scene session, s.raw("jawa/mod_settings_field", action="set") is refused NOT_THE_DRIVER, and s.act.tune is not built (scene_names.py still lists tune as 'not built', 2026-11-30). To test a mod with its switches off, write Config/Mod_<FolderName>_<ModClass>.xml with the game down and restart; delete the file after to return to defaults.
- Filed 2026-11-28: in a scene-library session, s.raw('jawa/mod_settings_field', action='set', ...) without the session's driver is refused by the companion (JawaBenchHands.SettingsDriver) and the scene does not check the reply, so a planted fault silently does not take and the planted run plays the shipped setting. Plant a setting through scene.open needs['overlay'] instead. Measured 2026-11-28, scene_ladder_weight run_cd8c0ff782: the planted run read SUCCESS.
item: OILGAS_BUILDABILITY_EXCISE_FOUND_NOT_FORGED
item: RIMMANDRAKE_BREAK_LADDER_UNDER_HEAVY_CLIMBER_LETTER_AND_CRUNCH
item: RIMMANDRAKE_DRIVE_EXPLOSIVEKNOCKBACK_IN_GAME_VISIT_ONE
home: skills/rimbridge
home: skills/rimbridge/references/silent-failures.md
