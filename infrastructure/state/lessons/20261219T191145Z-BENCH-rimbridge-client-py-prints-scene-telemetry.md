rimbridge_client.py prints a [scene-telemetry] line that echoes the params, braces and all, on the same output as the reply, so a caller that parses the first '{' reads the echo as the reply (a DriverHeldError refusal read as {"action": "list"}). Parse the JSON object that opens a line. Measured on Steve1 2026-12-19 (HanSolo walk.py bridge_json).
item: RIMMANDRAKE_HANSOLO_WALK_PY_SIGNS_PLACE_A_RUN_S_WALK
home: skills/rimbridge
