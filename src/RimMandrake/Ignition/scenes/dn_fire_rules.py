"""Ignition dense scenario dn_fire_rules (design/concepts/Ignition/version/live_plan.md): steady ordinary wind for the
three move-in / part-two fire behaviour stations side by side on one map (firefoam sprayer pathing, fire sense & meal
before fire duty, and fire-start marks for three distinct causes).

    python3 src/RimMandrake/Utils/range_live.py visit Ignition --game <free game> --scene dn_fire_rules   (staged by scenes/range_scenes.py)
"""
SCENARIO = "dn_fire_rules"
MEMBERS = ("sc_foam_path_through_fire", "sc_fire_sense", "sc_fire_start_mark")
BIG_MAP = True             # True: the dense stage save (dense.dense_save, 200 x 200); False: the game's ordinary stage save
MARGIN = 12             # cells kept clear around every station (the members' own margin when larger)
