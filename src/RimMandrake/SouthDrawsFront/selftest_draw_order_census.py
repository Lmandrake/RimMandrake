#!/usr/bin/env python3
"""selftest_draw_order_census.py - no plant or animal of ours larger than one cell falls outside South Draws Front (owner,
2026-12-22). Offline, a few seconds: draw_order_census.py --quick over src/, then planted defs that must read red or green.
The full census (sizes, inheritance through the vanilla Defs, our patches applied) is draw_order_census.py itself, about 3 min."""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import draw_order_census as C  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  %s" % (detail,)))
    if not ok:
        fails.append(name)


def planted(body):
    """quick()'s faults over a made-up source tree: enough plain defs to pass its floor, and `body`."""
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "RimMandrake", "X", "Defs")
        os.makedirs(p)
        with open(os.path.join(p, "a.xml"), "w", encoding="utf-8") as f:
            f.write("<Defs>%s%s</Defs>" % ("<ThingDef><defName>n</defName></ThingDef>" * 500, body))
        return C.quick(d)[1]


def main():
    try:
        n, faults = C.quick()
    except C.CouldNotLook as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    check("%d ThingDefs of ours: each plant and animal is on a layer and a drawer that the sort reaches" % n, not faults, faults[:5])
    tree = "<ThingDef><defName>P</defName><altitudeLayer>%s</altitudeLayer><plant><visualSizeRange>2~3</visualSizeRange></plant></ThingDef>"
    beast = "<ThingDef><defName>B</defName><altitudeLayer>%s</altitudeLayer><race><baseBodySize>3</baseBodySize></race></ThingDef>"
    check("a plant on MetaOverlays is red", len(planted(tree % "MetaOverlays")) == 1)
    check("a plant on a layer that does not exist is red", len(planted(tree % "Treetops")) == 1)
    check("a plant drawn in real time only is red", len(planted("<ThingDef ParentName='TreeBase'><defName>P</defName><drawerType>RealtimeOnly</drawerType></ThingDef>")) == 1)
    check("a plant that takes the layer's def from a parent of ours is still read as a plant", len(planted(
        "<ThingDef Name='OurBase' ParentName='PlantBase' Abstract='True'/><ThingDef ParentName='OurBase'><defName>P</defName><altitudeLayer>MetaOverlays</altitudeLayer></ThingDef>")) == 1)
    check("an animal off the Pawn layer is red", len(planted(beast % "Building")) == 1)
    for layer in ("FloorEmplacement", "LowPlant", "Building", "Item", "Skyfaller"):
        check("a plant on %s is green" % layer, not planted(tree % layer), planted(tree % layer))
    check("an animal on Pawn is green", not planted(beast % "Pawn"))
    check("a building on MetaOverlays is not ours to judge", not planted("<ThingDef><defName>W</defName><altitudeLayer>MetaOverlays</altitudeLayer></ThingDef>"))

    # the judge of the full census, on rows
    k = C.kernel_constants()
    row = {"defName": "x", "package": "mandrake.rm.x", "drawer": "MapMeshOnly", "thingClass": "Plant"}
    big = C.judge([dict(row, kind="plant", layer="FloorEmplacement", cells=1.1), dict(row, kind="plant", layer="FloorEmplacement", cells=1.0),
                   dict(row, kind="plant", layer="Skyfaller", cells=20.0), dict(row, kind="animal", layer="Pawn", cells=3.0)], k)
    check("full census: large ones are counted and ordered, one cell is not large", len(big) == 3 and not any(r["why"] for r in big), big)
    old = dict(k, LargePlantMinLayer=None, LargePlantMaxLayer=None, LargeSize=None)
    big = C.judge([dict(row, kind="plant", layer="FloorEmplacement", cells=1.1), dict(row, kind="plant", layer="LowPlant", cells=2.0)], old)
    check("full census: under the rule of before 2026-12-22 the ground mat of 1.1 cells is red", [bool(r["why"]) for r in big] == [True, False], big)
    print(("FAIL: %d check(s)" % len(fails)) if fails else "PASS: the sort reaches every large plant and animal of ours")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
