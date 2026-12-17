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

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
sys.path.insert(0, HERE)   # the 0.2.0 walk members (wk_*.py, walk_v020.py)
import dense  # noqa: E402
import dn_turn_north as D  # noqa: E402

SCENARIO = "walk_turn_north"
# the red sky joins his walk (Conductor act ct_000614, 2026-12-04: how red the whole sky goes is his call at the walk):
# sc_red_sun's broad pall aloft warms the walk map's one sky from +900 and clears after +4800 (its fixture schedule).
# Ignition 0.2.0 (2026-12-11): wk_incoming_fire takes sc_incoming_fire_upwind's place (same size and order, so the
# allocator keeps every 0.1.0 station where it was), and five walk members stage the other new bars after them
# (walk_v020.py: their triggers act before the +600 save; none places a wind of its own)
_WALK_SWAP = {"sc_plumes": "wk_plumes", "sc_ash": "wk_ash_lane", "sc_whole_fire": "wk_whole_fire", "sc_incoming_fire_upwind": "wk_incoming_fire"}
MEMBERS = tuple(_WALK_SWAP.get(m, m) for m in D.MEMBERS) + (
    "wk_red_sun", "wk_blast", "wk_fire_sense", "wk_foam_path", "wk_fire_start_mark", "wk_ash_storm")
BIG_MAP = True
MARGIN = D.MARGIN
EARLY_LOOK = {"tick": 600, "save": "IGNITION_0.1.0_WALK"}
# site_watch declarations for scene.open: walk_turn_north stages active fires across stations 1, 2, 6, 7, 8 and 9 and
# raises Ignition's own RM_SmokySky game condition; every other interferer (hostile, lord, threat, WeatherController) stays a breach.
DECLARED = (
    {"kind": "fire",
     "why": "Ignition's walk stations stage active grass and hay fires for the owner to inspect and play forward"},
    {"kind": "condition", "def": "RM_SmokySky",
     "why": "Ignition's Red sky station and active walk fires raise RM_SmokySky on the walk map"},
)

if __name__ == "__main__":
    dense.run(sys.modules[__name__])
