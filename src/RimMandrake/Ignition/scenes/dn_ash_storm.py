"""Ignition dense scenario dn_ash_storm (design/concepts/Ignition/version/live_plan.md): the ash storm. Alone: its ash fall is
map-wide, so every other member's station would be buried in ash and its readings changed.

    python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_ash_storm   (staged by scenes/range_scenes.py)
"""
SCENARIO = "dn_ash_storm"
MEMBERS = ("sc_ash_storm",)
BIG_MAP = False            # True: the dense stage save (dense.dense_save, made by daylight); False: the game's ordinary stage save
MARGIN = 4              # cells kept clear around every station (the members' own margin when larger)
