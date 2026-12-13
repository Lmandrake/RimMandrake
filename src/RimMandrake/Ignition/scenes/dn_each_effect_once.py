"""Ignition dense scenario dn_each_effect_once (design/concepts/Ignition/version/live_plan.md): one vanilla blast read on the
joint list (Ignition, Explosive Knockback, Baroque Biomes with Pyrelands). Alone: it runs on another mod list than every
other member, and its blast would soot and smoke beside their stations.

    python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_each_effect_once   (staged by scenes/range_scenes.py)
"""
SCENARIO = "dn_each_effect_once"
MEMBERS = ("sc_each_effect_once",)
BIG_MAP = False            # True: the dense stage save (dense.dense_save, made by daylight); False: the game's ordinary stage save
MARGIN = 4              # cells kept clear around every station (the members' own margin when larger)
