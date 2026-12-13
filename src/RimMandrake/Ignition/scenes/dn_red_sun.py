"""Ignition dense scenario dn_red_sun (design/concepts/Ignition/version/live_plan.md): the declared pall over sunlit water. Alone: the sky's redness is one map-wide read of the pall's cover of the map's sky, so any other member's smoke would change the reading the bar decides.

    python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_red_sun   (staged by scenes/range_scenes.py)
"""
SCENARIO = "dn_red_sun"
MEMBERS = ("sc_red_sun",)
BIG_MAP = True             # True: the dense stage save (dense.dense_save, made by daylight); False: the game's ordinary stage save
MARGIN = 4              # cells kept clear around every station (the members' own margin when larger)
