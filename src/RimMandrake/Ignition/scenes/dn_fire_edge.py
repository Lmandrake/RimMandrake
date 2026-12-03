"""Ignition dense scenario dn_fire_edge (design/concepts/Ignition/version/live_plan.md): calm, then ordinary wind toward +x, then the turn (RM_IgnitionFixture_WindScript_EdgeDay): prepared breaks, the crew and the flank that becomes the head. Alone: its 64 x 64 station and its wind day are its own.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\dn_fire_edge.py --game ArchSmall
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dense  # noqa: E402

SCENARIO = "dn_fire_edge"
MEMBERS = ("sc_fire_edge",)
BIG_MAP = False             # True: the dense stage save (dense.dense_save, -); False: the game's ordinary stage save
MARGIN = 4              # cells kept clear around every station (the members' own margin when larger)

if __name__ == "__main__":
    dense.run(sys.modules[__name__])
