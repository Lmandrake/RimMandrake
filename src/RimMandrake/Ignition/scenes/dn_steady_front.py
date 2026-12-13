"""Ignition dense scenario dn_steady_front (design/concepts/Ignition/version/live_plan.md): one steady ordinary wind toward +x (RM_IgnitionFixture_WindScript_Steady), the long black lane and the escape halves. Kept apart from dn_steady_works: a broad front's inflow and its ember arcs would reach the small stations' readers and fuel.

    python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_steady_front   (staged by scenes/range_scenes.py)
"""
SCENARIO = "dn_steady_front"
MEMBERS = ("sc_black",)
BIG_MAP = True             # True: the dense stage save (dense.dense_save, 200 x 200); False: the game's ordinary stage save
MARGIN = 12             # cells kept clear around every station (the members' own margin when larger)
