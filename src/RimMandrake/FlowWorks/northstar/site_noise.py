"""site_noise.py: the one disturbance a FlowWorks live test on the dry calm site expects, shared by its runners.

In-game visit 14 (2026-11-28, ArchBig, flowworks_list): Pyrelands (in mandrake.rm.biomes) sends one ThreatSmall letter "No water
here" per player home with no open water (MapComponent_BurnLine.WarnIfDry); the dry calm site has none. Beside a test's own
declared hostile it voided plot_G_pit (extension_proof, 18:03 PST) and sc_hole_prison (concept_scenes, 21:50 PST):
clockgate.is_fixture_arrival refuses any threat letter. Each runner runs inside clockgate.expected_disturbance(*SITE_NOISE):
exactly that letter, and the arrival of a hostile the test declared (clockgate.declare_fixture), resume; nothing else does
(selftest_extension_proof_site_letter.py).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_MODCHECK = os.path.join(HERE, "..", "..", "Utils", "modcheck")
if _MODCHECK not in sys.path:
    sys.path.insert(0, _MODCHECK)

import clockgate as CG  # noqa: E402

DRY_LAND_LETTER = "No water here"


def _site_noise(t):
    if t.get("critical"):
        return False
    if t.get("kind") == "letter":
        return t.get("subject") == DRY_LAND_LETTER
    return t.get("kind") == "hostile_arrival" and CG._thing_number(t.get("subjectId")) in CG.FIXTURE_IDS


SITE_NOISE = ("Pyrelands' one-time dry-land letter beside the test's own fixture", _site_noise)
