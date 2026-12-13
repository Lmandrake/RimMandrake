"""Ignition dense scenario dn_fire_edge (design/concepts/Ignition/version/live_plan.md): calm, then ordinary wind toward +x, then the turn (RM_IgnitionFixture_WindScript_EdgeDay): prepared breaks, the crew and the flank that becomes the head. Alone: its 64 x 64 station and its wind day are its own.

    python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_fire_edge   (staged by scenes/range_scenes.py)
"""
SCENARIO = "dn_fire_edge"
MEMBERS = ("sc_fire_edge",)
BIG_MAP = False             # True: the dense stage save (dense.dense_save, -); False: the game's ordinary stage save
MARGIN = 4              # cells kept clear around every station (the members' own margin when larger)
