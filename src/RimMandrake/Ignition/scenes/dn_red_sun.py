"""Ignition dense scenario dn_red_sun (design/concepts/Ignition/version/live_plan.md): the declared pall over sunlit water. Alone: the sky's redness is one map-wide read of the pall's cover of the map's sky, so any other member's smoke would change the reading the bar decides.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\dn_red_sun.py --game ArchSmall
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dense  # noqa: E402

SCENARIO = "dn_red_sun"
MEMBERS = ("sc_red_sun",)
BIG_MAP = True             # True: the dense stage save (dense.dense_save, made by daylight); False: the game's ordinary stage save
MARGIN = 4              # cells kept clear around every station (the members' own margin when larger)

if __name__ == "__main__":
    dense.run(sys.modules[__name__])
