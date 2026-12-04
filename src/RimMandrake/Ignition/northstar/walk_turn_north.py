"""Ignition 0.1.0 walk save: the stations of dn_turn_north (plumes, ash, whole fire) and the red sky (sc_red_sun) staged
on the dense stage map, kept as the save IGNITION_0.1.0_WALK at +600 (the fire lit and running east, the crew waiting, the wind turn to come at +1500).

The walk bar is whole_fire ("A player can read a turning fire, pull a crew into clean air and reclaim supplies after the
ash settles"): he plays it forward himself, so the save is a start state, not an aftermath (walk_twins.py). The run goes on
to the end of the scenario; it is not a test of any bar (its run line is EXPLORED, and the save stamps the process
EXPLORED, so build it after the counting runs of a visit). Signs and the grid key are placed on the loaded save after.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\northstar\\walk_turn_north.py --game ArchSmall
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scenes"))
import dense  # noqa: E402
import dn_turn_north as D  # noqa: E402

SCENARIO = "walk_turn_north"
# the red sky joins his walk (Conductor act ct_000614, 2026-12-04: how red the whole sky goes is his call at the walk):
# sc_red_sun's broad pall aloft warms the walk map's one sky from +900 and clears after +4800 (its fixture schedule)
MEMBERS = D.MEMBERS + ("sc_red_sun",)
BIG_MAP = True
MARGIN = D.MARGIN
EARLY_LOOK = {"tick": 600, "save": "IGNITION_0.1.0_WALK"}

if __name__ == "__main__":
    dense.run(sys.modules[__name__])
