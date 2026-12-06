"""Ignition dense scenario dn_ash_storm (design/concepts/Ignition/version/live_plan.md): the ash storm. Alone: its ash fall is
map-wide, so every other member's station would be buried in ash and its readings changed.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\dn_ash_storm.py --game ArchSmall
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dense  # noqa: E402

SCENARIO = "dn_ash_storm"
MEMBERS = ("sc_ash_storm",)
BIG_MAP = False            # True: the dense stage save (dense.dense_save, made by daylight); False: the game's ordinary stage save
MARGIN = 4              # cells kept clear around every station (the members' own margin when larger)

if __name__ == "__main__":
    dense.run(sys.modules[__name__])
