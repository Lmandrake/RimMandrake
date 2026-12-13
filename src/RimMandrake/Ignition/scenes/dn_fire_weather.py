"""Ignition dense scenario dn_fire_weather (design/concepts/Ignition/version/live_plan.md): one steady ordinary wind toward +x (RM_IgnitionFixture_WindScript_Steady): four matched arms of a broad hot front. Alone: its bar reads the map's strongest column (columnX, columnZ), so any other fire on the map can be that column (live pass 1: the black lane was).

    python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_fire_weather   (staged by scenes/range_scenes.py)
"""
SCENARIO = "dn_fire_weather"
MEMBERS = ("sc_fire_weather",)
BIG_MAP = False             # True: the dense stage save (dense.dense_save, -); False: the game's ordinary stage save
MARGIN = 4              # cells kept clear around every station (the members' own margin when larger)
