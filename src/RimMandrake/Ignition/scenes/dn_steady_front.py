"""Ignition dense scenario dn_steady_front (design/concepts/Ignition/version/live_plan.md): one steady ordinary wind toward +x (RM_IgnitionFixture_WindScript_Steady), the broad fires: the long black lane, the escape halves, then the fire-weather arms most downwind (the strongest ember arcs land on bare map). Kept apart from dn_steady_works: a broad front's inflow and its ember arcs would reach the small stations' readers and fuel.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\dn_steady_front.py --game ArchSmall
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dense  # noqa: E402

SCENARIO = "dn_steady_front"
MEMBERS = ("sc_black", "sc_air_and_escape", "sc_fire_weather")
BIG_MAP = True             # True: the dense stage save (dense.dense_save, 200 x 200); False: the game's ordinary stage save
MARGIN = 12             # cells kept clear around every station (the members' own margin when larger)

if __name__ == "__main__":
    dense.run(sys.modules[__name__])
