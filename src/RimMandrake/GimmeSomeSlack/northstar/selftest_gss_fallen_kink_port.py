#!/usr/bin/env python3
"""selftest_gss_fallen_kink_port.py: validation_aerial.kink_turns (the Python copy of CordShapeAudit.Kinks that decides the live row
FW_open_ground_no_kink, bar fallen_wire_curves_onto_ground) reads what the mod's own instrument reads.

Danger guarded: the copy drifted from Geo.Resample (it stepped by chord distance from the last sample, not evenly by arc), and on a
tight ground coil it read a 51.2 degree kink where CordShapeAudit.Kinks read 47.0 on the same drawn points, so a live row failed the
mod for the check's own error (ArchSmall, visit 1 of 0.4.0, 2026-12-10; the C# reading by SelfTest --kink-file).
Cases: the three wires drawn live (evidence fw_open_ground_kink_51deg_archsmall.json) read 40.0, 41.3 and 47.0 degrees worst, no
kink (the C# readings); a planted bent rod (a 60 degree corner, points 0.04 apart) reads a kink. Exit 0 all hold, 1 any fails."""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GSS = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(GSS, "..", "..", ".."))
sys.path.insert(0, GSS)
import validation_aerial as VA  # noqa: E402

EVIDENCE = os.path.join(REPO, "design", "concepts", "GimmeSomeSlack", "version", "in_game", "visit_1", "evidence",
                        "fw_open_ground_kink_51deg_archsmall.json")
CSHARP = {141: 40.0, 264: 41.3, 297: 47.0}        # SelfTest --kink-file, worst turn per wire (point count -> degrees)


def main():
    fails = []
    wires = [w for w in json.load(open(EVIDENCE))["fallenpts"]["wires"] if w.get("at") == [116, 185]]
    if sorted(len(w["pts"]) for w in wires) != sorted(CSHARP):
        print("COULD NOT LOOK: the evidence holds %s wires, not the three read in C#" % [len(w["pts"]) for w in wires])
        return 2
    for w in wires:
        t = VA.kink_turns(w["pts"])
        worst = max(x[1] for x in t)
        ok = abs(worst - CSHARP[len(w["pts"])]) < 0.05 and worst < VA.KINK_DEG
        print("%s live wire %d pts: worst %.1f deg (C# %.1f)" % ("PASS" if ok else "FAIL", len(w["pts"]), worst, CSHARP[len(w["pts"])]))
        if not ok:
            fails.append(len(w["pts"]))
    a = math.radians(60)
    pts = [(i * 0.04, 0.0) for i in range(60)]
    x0 = pts[-1][0]
    pts += [(x0 + i * 0.04 * math.cos(a), i * 0.04 * math.sin(a)) for i in range(1, 60)]
    worst = max(x[1] for x in VA.kink_turns(pts))
    ok = worst >= VA.KINK_DEG
    print("%s planted 60 degree corner: worst %.1f deg (a kink at %.0f or more)" % ("PASS" if ok else "FAIL", worst, VA.KINK_DEG))
    if not ok:
        fails.append("planted")
    # CordShapeAudit.KinkDeg is the C# cutoff. Both fixtures can still pass if only the Python cutoff drifts.
    cutoff_ok = VA.KINK_DEG == 50.0
    print("%s kink cutoff: %g deg (C# 50)" % ("PASS" if cutoff_ok else "FAIL", VA.KINK_DEG))
    return 1 if fails or not cutoff_ok else 0


if __name__ == "__main__":
    sys.exit(main())
