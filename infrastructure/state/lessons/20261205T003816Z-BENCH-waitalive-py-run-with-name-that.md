waitalive.py run with a --name that an earlier job of the same run already used starts the new job as <name>-2 and writes its output there; a script that reads waitalive/<run>/<name>/out then reads the OLD job's output and reports its verdict as the new one (Ignition visit 2, 2026-12-04: a dn_turn_north rerun read the pre-repair FAIL). Give each waitalive job a unique name (append a time) or parse the 'job <name>' line it prints.
item: RIMMANDRAKE_DRIVE_IGNITION_IN_GAME_ACCEPTANCE_VISIT_TWO
home: skills/live-debugging-proof-harness
