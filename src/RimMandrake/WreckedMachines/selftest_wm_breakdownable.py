#!/usr/bin/env python3
"""Every processing level of this mod can break down: the Kludged and the Refurbished def of each line whose donor has a processor comp holds CompProperties_Breakdownable.

The danger: both levels say they break down ("breaks down often" on the Kludged, "a little less reliable" on the Refurbished) and
onboard.py stamps VEF_BuildingBreakdownFactor on them (x2, x1.5), but the factory mod's original smelter has no
CompProperties_Breakdownable, so the stamped levels had none either: a level never broke down, and the factor changed nothing.
Seen live 2026-12-12, WreckedMachines range rehearsal (sc_marks_agree: jawa/comp_set "Breakdownable" on the Kludged smelter
answered "No comp matches"; live comps listed, none a Breakdownable).

Reads the shipped level defs offline. Rules: a Kludged or Refurbished def with a processor comp holds exactly one Breakdownable
comp; a Wrecked def (inert) holds none; a level without a processor comp (the autofarmer) is not asked for one.

Exit 0 all hold; 1 a fault; 2 could not read.
"""
import glob
import os
import sys

from lxml import etree

HERE = os.path.dirname(os.path.abspath(__file__))
PROCESSOR = "PipeSystem.CompProperties_AdvancedResourceProcessor"
BREAKDOWNABLE = "CompProperties_Breakdownable"


def level_defs(mod=HERE):
    """[(defName, [comp Class, ...])] of every level def of the mod's line files (Wrecked, Kludged, Refurbished)."""
    out = []
    for path in sorted(glob.glob(os.path.join(mod, "Defs", "ThingDefs_Buildings", "*.xml"))):
        for d in etree.parse(path).getroot():
            if not isinstance(d.tag, str) or d.tag != "ThingDef":
                continue
            nm = d.findtext("defName") or ""
            if nm.endswith(("_Wrecked", "_Kludged", "_Refurbished")):
                out.append((nm, [li.get("Class") for li in d.findall("comps/li")]))
    return out


def faults(defs):
    out = []
    for nm, comps in defs:
        n = comps.count(BREAKDOWNABLE)
        if nm.endswith("_Wrecked"):
            if n:
                out.append("%s: a Wrecked def is inert and holds a Breakdownable comp" % nm)
        elif PROCESSOR in comps and n != 1:
            out.append("%s: has a processor comp and %d Breakdownable comps (want 1)" % (nm, n))
    return out


def main():
    try:
        defs = level_defs()
    except (OSError, etree.XMLSyntaxError) as exc:
        print("COULD NOT READ: %s" % exc)
        return 2
    proc = [nm for nm, c in defs if PROCESSOR in c and not nm.endswith("_Wrecked")]
    if len(proc) < 30:
        print("COULD NOT READ: only %d processing levels found (want over 30)" % len(proc))
        return 2
    # planted faults: the check must be able to fail, and to stay green
    plain = [("X_Kludged", [PROCESSOR]), ("X_Refurbished", [PROCESSOR])]
    planted = faults(plain)
    ok_def = [("X_Kludged", [PROCESSOR, BREAKDOWNABLE]), ("X_Refurbished", [PROCESSOR, BREAKDOWNABLE, ]), ("Y_Kludged", ["CompProperties_Power"]),
              ("X_Wrecked", [])]
    twice = faults([("X_Kludged", [PROCESSOR, BREAKDOWNABLE, BREAKDOWNABLE])])
    wrecked = faults([("X_Wrecked", [BREAKDOWNABLE])])
    if len(planted) != 2 or faults(ok_def) or not twice or not wrecked:
        print("SELFTEST OF THE CHECK FAILED: planted %d/2, green %s, twice %s, wrecked %s" % (len(planted), faults(ok_def), twice, wrecked))
        return 1
    bad = faults(defs)
    for b in bad:
        print("FAIL " + b)
    print("selftest_wm_breakdownable: %s (%d processing levels read, %d faults)" % ("PASS" if not bad else "FAIL", len(proc), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
