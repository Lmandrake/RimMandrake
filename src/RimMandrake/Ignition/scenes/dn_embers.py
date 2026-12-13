"""Ignition dense scenario dn_embers (design/concepts/Ignition/version/live_plan.md): calm, then a wind that rises to a held gale (RM_IgnitionFixture_WindScript_Ramp): sparks in calm and arcs across a break in the gale. Alone: the gale would spot embers into any other station's fuel.

    python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_embers   (staged by scenes/range_scenes.py)
"""
SCENARIO = "dn_embers"
MEMBERS = ("sc_embers",)
BIG_MAP = False             # True: the dense stage save (dense.dense_save, -); False: the game's ordinary stage save
MARGIN = 4              # cells kept clear around every station (the members' own margin when larger)
