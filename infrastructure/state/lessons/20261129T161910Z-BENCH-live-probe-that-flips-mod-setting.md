A live probe that flips a mod setting through jawa/mod_settings_field must put it back before it exits: mod settings are global, not in the save, so a site reload does not restore them, and every later chain reads the flipped value as its 'prior' and restores to it. Pyrelands 0.2.0 visit 1: scorch_burn_probe.py left five fire switches off and 25 chain runs inherited them until gate A's 3.3 row showed it.
item: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_ACCEPTANCE_VISIT_ONE
home: skills/live-debugging-proof-harness
