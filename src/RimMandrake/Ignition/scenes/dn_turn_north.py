"""Ignition dense scenario dn_turn_north (design/concepts/Ignition/version/live_plan.md): ordinary wind toward +x, turning toward +z at +1500 (RM_IgnitionFixture_WindScript_TurnNorth): the plumes, the ash fall and burial, and the whole fire with its crew and sweep.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\dn_turn_north.py --game ArchSmall
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dense  # noqa: E402

SCENARIO = "dn_turn_north"
MEMBERS = ("sc_plumes", "sc_ash", "sc_whole_fire")
BIG_MAP = True             # True: the dense stage save (dense.dense_save, 200 x 200); False: the game's ordinary stage save
MARGIN = 12              # cells kept clear around every station (the members' own margin when larger)
# the early-look keeper save (plan.md line 12): the turning grass fire with its embers and the ash drift and burial on
# the map at once, +3000 after staging (the turn came at +1500; the whole fire burns and the ash falls)
EARLY_LOOK = {"tick": 3000, "save": "EarlyLook_Ignition_0.1.0"}

if __name__ == "__main__":
    dense.run(sys.modules[__name__])
