"""Ignition dense scenario dn_each_effect_once (design/concepts/Ignition/version/live_plan.md): one vanilla blast read on the
joint list (Ignition, Explosive Knockback, Baroque Biomes with Pyrelands). Alone: it runs on another mod list than every
other member, and its blast would soot and smoke beside their stations.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\dn_each_effect_once.py --game <free game>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dense  # noqa: E402

SCENARIO = "dn_each_effect_once"
MEMBERS = ("sc_each_effect_once",)
BIG_MAP = False            # True: the dense stage save (dense.dense_save, made by daylight); False: the game's ordinary stage save
MARGIN = 4              # cells kept clear around every station (the members' own margin when larger)

if __name__ == "__main__":
    dense.run(sys.modules[__name__])
