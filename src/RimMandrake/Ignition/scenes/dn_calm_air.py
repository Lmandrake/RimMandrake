"""Ignition dense scenario dn_calm_air (design/concepts/Ignition/version/live_plan.md): true calm (every member stages RM_IgnitionFixture_WindScript_Calm; sc_shimmer stages no script and takes the calm). Smoke banks on a shot line, breathing lanes with smoke and gas, sealed and vented rooms beside an outdoor plume, and the shimmer court, side by side on one map.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\dn_calm_air.py --game ArchSmall
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dense  # noqa: E402

SCENARIO = "dn_calm_air"
MEMBERS = ("sc_cover", "sc_breathing", "sc_shelter", "sc_shimmer")
BIG_MAP = True             # True: the dense stage save (dense.dense_save, 200 x 200); False: the game's ordinary stage save
MARGIN = 8              # cells kept clear around every station (the members' own margin when larger)

if __name__ == "__main__":
    dense.run(sys.modules[__name__])
