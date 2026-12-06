"""Ignition dense scenario dn_fire_rules (design/concepts/Ignition/version/live_plan.md): steady ordinary wind for the
three move-in / part-two fire behaviour stations side by side on one map (firefoam sprayer pathing, fire sense & meal
before fire duty, and fire-start marks for three distinct causes).

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\dn_fire_rules.py --game ArchSmall
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dense  # noqa: E402

SCENARIO = "dn_fire_rules"
MEMBERS = ("sc_foam_path_through_fire", "sc_fire_sense", "sc_fire_start_mark")
BIG_MAP = True             # True: the dense stage save (dense.dense_save, 200 x 200); False: the game's ordinary stage save
MARGIN = 12             # cells kept clear around every station (the members' own margin when larger)

if __name__ == "__main__":
    dense.run(sys.modules[__name__])
