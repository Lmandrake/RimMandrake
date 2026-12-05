A JawaBench settings overlay taints the whole game process: once a scene such as Ignition's sc_settings applies one, every later scene run in that process is stamped TUNED and SAVE_DIRTY, and the scene verdict ledger counts it for no bar (Ignition visit 2, 2026-12-04: a dn_turn_north rerun and the walk build after sc_settings counted nothing). Run settings scenes last in a pass, and restart the game before any counting rerun or walk build that follows one.
item: RIMMANDRAKE_DRIVE_IGNITION_IN_GAME_ACCEPTANCE_VISIT_TWO
home: skills/live-debugging-proof-harness
