In a modcheck chain, t.set_setting and t.bridge_call do nothing once a component has failed (Suite._guard). A setting a scene changed through its own probe is not in the runner's remembered-settings restore, so a failed run leaves it changed for every later chain on that game (Graffiti: raiderPressureMode left at sooner refused every later preflight, a whole batch lost). Restore such a setting in a finally through t.session.call, guarded for t.session None in the declaration pass.
distinct: about the suite guard skipping a restore after a failure, not about clock or hold state
item: RIMMANDRAKE_DRIVE_GRAFFITI_IN_GAME_ACCEPTANCE_VISIT_ONE
home: skills/live-debugging-proof-harness
