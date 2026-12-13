"""Ignition dense scenario dn_turning_wind (design/concepts/Ignition/version/live_plan.md): the wind readers through ordinary wind, a gust, calm, a settled turn and a held bearing (RM_IgnitionFixture_WindScript_Turn). Alone: no other bar is decided under this wind history.

    python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_turning_wind   (staged by scenes/range_scenes.py)
"""
SCENARIO = "dn_turning_wind"
MEMBERS = ("sc_turning_wind",)
BIG_MAP = False             # True: the dense stage save (dense.dense_save, -); False: the game's ordinary stage save
MARGIN = 4              # cells kept clear around every station (the members' own margin when larger)
