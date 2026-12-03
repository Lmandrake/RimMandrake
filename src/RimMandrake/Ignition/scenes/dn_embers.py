"""Ignition dense scenario dn_embers (design/concepts/Ignition/version/live_plan.md): calm, then a wind that rises to a held gale (RM_IgnitionFixture_WindScript_Ramp): sparks in calm and arcs across a break in the gale. Alone: the gale would spot embers into any other station's fuel.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\dn_embers.py --game ArchSmall
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dense  # noqa: E402

SCENARIO = "dn_embers"
MEMBERS = ("sc_embers",)
BIG_MAP = False             # True: the dense stage save (dense.dense_save, -); False: the game's ordinary stage save
MARGIN = 4              # cells kept clear around every station (the members' own margin when larger)

if __name__ == "__main__":
    dense.run(sys.modules[__name__])
