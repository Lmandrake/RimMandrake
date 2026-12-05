To replay rerun_relation on git history, build Relation at the commit and call rel.declare() with that commit's exercises.json: Relation reads exercises.json from the working tree, and every other input through git, so a replay that skips declare() relates old commits with today's declarations and gives wrong send-backs (sim/replay.py Context.decl_at).
item: RIMMANDRAKE_SIMULATE_IN_GAME_ACCEPTANCE_POLICIES_REPLAY_IGNITION
home: design/specs/2026-12-05-in-game-acceptance-grill/sim/replay.py
