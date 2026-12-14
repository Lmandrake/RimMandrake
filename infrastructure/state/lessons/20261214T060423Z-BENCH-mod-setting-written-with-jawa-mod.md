A mod setting written with jawa/mod_settings_field before scene.py accept does not hold: scene.open resets settings, so the scene runs on defaults with no TUNED stamp (EK visit 5: Ignition switches read back True after the run). To run a scene with a setting changed, put the entries in the scene's needs overlay, and read the field back inside the session at the deciding tick.
item: RIMMANDRAKE_DRIVE_EXPLOSIVEKNOCKBACK_IN_GAME_VISIT_FIVE_RUN_TWO
home: skills/rimbridge
