#!/usr/bin/env python3
"""Bar grass_still_seen_under_ash: Pyrelands' grasses stay drawn under any ash depth in the composed Baroque Biomes package.

The mod stores ash as vanilla sand depth, and vanilla stops drawing a thing whose cell's snow or sand depth passes
ThingDef.hideAtSnowOrSandDepth. 9df96a1a4f dropped the grasses' 0.5 and left the field at vanilla's 99999 default; but
MovingDunes, composed into the same package (Biomes.compose.json), sets every plant def still at 99999 to its
RM_Dunes_Globals plantHideDepth (0.55) at startup (MovingDunesMod.ApplyHideDepths: "any def that states its own opinion
keeps it"). Live, 2026-11-29 visit 1: jawa/get_defs read 0.55 on both grasses, and grass under 0.75 ash was not drawn.
So each grass must STATE a hide depth of at least 1 (never hidden: ash depth tops out below 1).

python3 src/RimMandrake/Pyrelands/selftest_pyrelands_grass_hide_depth.py     exit 0 PASS, 1 FAIL, 2 could not look."""
import json
import os
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
GRASSES = {"RM_FE_Plant_EmberGrass": "src/RimMandrake/Pyrelands/Defs/ThingDefs_Plants/EmberGrass.xml",
           "RM_FE_Plant_Quickgrass": "src/RimMandrake/Pyrelands/Defs/ThingDefs_Plants/Quickgrass.xml"}
DUNES = "src/RimMandrake/MovingDunes/Defs/DuneMaterialDefs/Materials.xml"
COMPOSE = "src/RimMandrake/Biomes.compose.json"
VANILLA_DEFAULT = 99999.0


def stated_depth(path, defname):
    """-> the hideAtSnowOrSandDepth the def states, None when it states none; raises when the def is not there."""
    for d in ET.parse(os.path.join(ROOT, path)).getroot().iter("ThingDef"):
        if (d.findtext("defName") or "").strip() == defname:
            v = d.findtext("hideAtSnowOrSandDepth")
            return float(v) if v is not None else None
    raise LookupError("%s not in %s" % (defname, path))


def effective(stated, dunes_on, dunes_depth):
    """Pure. The depth the game uses after MovingDunes' startup pass."""
    base = VANILLA_DEFAULT if stated is None else stated
    return dunes_depth if dunes_on and base >= VANILLA_DEFAULT else base


def main():
    fails = []
    try:
        compose = json.dumps(json.load(open(os.path.join(ROOT, COMPOSE))))
        dunes_on = "MovingDunes" in compose and "Pyrelands" in compose
        g = ET.parse(os.path.join(ROOT, DUNES)).getroot()
        dd = [float(e.text) for e in g.iter("plantHideDepth")]
        apply_ = [e.text.strip().lower() for e in g.iter("applyHideDepths")]
        if not dd:
            print("UNMEASURED: no plantHideDepth in %s" % DUNES)
            return 2
        dunes_on = dunes_on and "false" not in apply_
        rows = dict((n, stated_depth(p, n)) for n, p in GRASSES.items())
    except (OSError, ValueError, LookupError, ET.ParseError) as e:
        print("UNMEASURED: %s" % e)
        return 2
    # the rule itself, on fixed cases
    for stated, on, want in ((None, True, dd[0]), (None, False, VANILLA_DEFAULT), (9999.0, True, 9999.0), (0.5, True, 0.5)):
        if effective(stated, on, dd[0]) != want:
            fails.append("effective(%r, %r) != %r" % (stated, on, want))
    for n, stated in rows.items():
        eff = effective(stated, dunes_on, dd[0])
        ok = eff >= 1.0
        print("%s %s: states %r, MovingDunes composed %s (plantHideDepth %.2f) -> drawn up to ash depth %r (need >= 1)"
              % ("ok  " if ok else "FAIL", n, stated, dunes_on, dd[0], eff))
        if not ok:
            fails.append(n)
    print("selftest_pyrelands_grass_hide_depth: %s" % ("PASS" if not fails else "FAIL %s" % fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
