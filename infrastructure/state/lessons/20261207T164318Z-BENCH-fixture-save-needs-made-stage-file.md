A scene.py fixture save made by its own stage script (a debug quicktest colony saved with rimworld/save_game) has no made stage file in scratch/scene_stages/made, so every scene.py accept receipt names map kind None and the scene verdict ledger counts none of its SUCCESS runs (maturation next: 'the scene verdict ledger reads ZERO ... a receipt is not a verdict'). Register the save as a colony stage (scene_world.RealWorld().stage_made(save, Stage(save, 'colony', size))) and give the check map_kinds that accept it, then re-run on a fresh game process. FlowWorks visit 1, 2026-12-07.

The made stage file is per machine: copying a fixture .rws from Archmagi to SteveDesktop without scratch/scene_stages/made/<save>.json gives the same map-kind-None receipts (FlowWorks visit 3, 2026-12-10). Copy the stage file with the save.
item: RIMMANDRAKE_DRIVE_FLOWWORKS_IN_GAME_VISIT_ONE_RUN_TWO
home: skills/live-debugging-proof-harness
