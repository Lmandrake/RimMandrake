A bridge port probe from WSL (python3 socket to 127.0.0.1:5174) reads closed while the game's bridge answers: WSL does not reach Windows localhost here. Probe with python.exe, or read ./game (it says 'bridge answers'); a WSL-side wait loop burned 40 min on a game that was up.

A WSL python tool that needs bridge calls opens them with scene_world.bridge(game): on WSL it sends each call through one python.exe child that holds the socket (RelayBridge, 2026-12-04). A WSL scene_world.RealBridge always ends NO_GAME on Archmagi. A test that fakes the bridge for a WSL tool patches scene_world.bridge, not RealBridge.
item: RIMMANDRAKE_BUILD_SLACK_SHOCK_SWITCH_TWO_BARS_LEFT
