"""Ignition dense scenario dn_turning_wind (design/concepts/Ignition/version/live_plan.md): the wind readers through ordinary wind, a gust, calm, a settled turn and a held bearing (RM_IgnitionFixture_WindScript_Turn). Alone: no other bar is decided under this wind history.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\dn_turning_wind.py --game ArchSmall
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dense  # noqa: E402

SCENARIO = "dn_turning_wind"
MEMBERS = ("sc_turning_wind",)
BIG_MAP = False             # True: the dense stage save (dense.dense_save, -); False: the game's ordinary stage save
MARGIN = 4              # cells kept clear around every station (the members' own margin when larger)

if __name__ == "__main__":
    dense.run(sys.modules[__name__])
