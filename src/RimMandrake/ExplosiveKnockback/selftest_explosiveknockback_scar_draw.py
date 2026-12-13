"""Offline guard (bar blast_show_crater_scar): every blast scar def is drawn in real time, never in its section's map mesh.

The danger: a scar drawn wider than one cell in the section map mesh (drawerType MapMeshOnly) showed in game only inside
the 17x17-cell map section of its centre cell; past that section's east and north lines nothing was drawn. In-game visit 2
of 0.3.0: the art judge refused blast_show_crater_scar on he_tile and anti_soil (visit_2/evidence/art_judge_sc_blast_show.md),
and the live check proof/scar_section_corner.py read the cut: own quadrant 25.6 and 9.0, the three quadrants past the
lines 0.0 to 0.8 (visit_2/evidence/scar_section_corner_red.txt). A RealtimeOnly thing is drawn whole wherever it is in view.

The live check proof/scar_section_corner.py decides the bar; this test keeps the def from going back. Exit 0 green, 1 red.
"""
import os
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SCARS = os.path.join(HERE, "Defs", "ThingDefs", "RM_KnockbackBlast_Scars.xml")
PREFIX = "RM_KnockbackBlast"          # RM_KnockbackShow.ScarPrefix


def scar_draw_faults(path=SCARS):
    """-> (number of scar defs read, [defName: fault]) for each scar def not drawn in real time."""
    faults, n = [], 0
    for td in ET.parse(path).getroot().iter("ThingDef"):
        name = (td.findtext("defName") or "").strip()
        if not name.startswith(PREFIX):
            continue
        n += 1
        drawer = (td.findtext("drawerType") or "").strip()
        if drawer != "RealtimeOnly":
            faults.append("%s: drawerType %s, want RealtimeOnly (a section-mesh scar is cut at its section's lines)"
                          % (name, drawer or "(inherited)"))
    return n, faults


def main():
    n, faults = scar_draw_faults()
    if n == 0:
        print("RED: no scar def read in %s" % SCARS)
        return 1
    for f in faults:
        print("RED: " + f)
    print("%s: %d scar defs, %d drawn outside real time" % ("RED" if faults else "GREEN", n, len(faults)))
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
