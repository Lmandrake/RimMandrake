"""Ignition dense scenario dn_steady_works (design/concepts/Ignition/version/live_plan.md): one steady ordinary wind toward +x (RM_IgnitionFixture_WindScript_Steady). The hot wall first (its far face is upwind, and the first station is the most upwind one), then the fan corridors, the fire orders and the blast, downwind of it in that order.

    python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_steady_works   (staged by scenes/range_scenes.py)
"""
SCENARIO = "dn_steady_works"
MEMBERS = ("sc_hot_wall", "sc_fan", "sc_fire_orders", "sc_blast")
BIG_MAP = True             # True: the dense stage save (dense.dense_save, 200 x 200); False: the game's ordinary stage save
MARGIN = 12             # cells kept clear around every station (the members' own margin when larger)
