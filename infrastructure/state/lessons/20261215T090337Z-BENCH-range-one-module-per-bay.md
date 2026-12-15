A range whose 13 bays all name one adapter module (range.json module) gives every bay the same fingerprint input: the static import walk reads every scene file of the mod, so an edit of one scene restages all 13 bays (Ignition, 2026-12-15: 36 files per bay). Give each bay its own small module that imports only its scene and members (Ignition bay_<scenario>.py); a dynamic importlib.import_module(name) is invisible to the walk, so keep the per-bay imports static.
item: RIMMANDRAKE_NIGHT_ORDER_OF_2026_12_14_LAUNCH_THE_IGNITION
home: skills/live-debugging-proof-harness
