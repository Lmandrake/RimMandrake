"""Ignition dense scenario dn_steady_works (design/concepts/Ignition/version/live_plan.md): one steady ordinary wind toward +x (RM_IgnitionFixture_WindScript_Steady). The hot wall first (its far face is upwind, and the first station is the most upwind one), then the fan corridors, the fire orders and the blast, downwind of it in that order.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\dn_steady_works.py --game ArchSmall
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dense  # noqa: E402

SCENARIO = "dn_steady_works"
MEMBERS = ("sc_hot_wall", "sc_fan", "sc_fire_orders", "sc_blast")
BIG_MAP = True             # True: the dense stage save (dense.dense_save, 200 x 200); False: the game's ordinary stage save
MARGIN = 12             # cells kept clear around every station (the members' own margin when larger)

if __name__ == "__main__":
    dense.run(sys.modules[__name__])
