#!/usr/bin/env python3
"""selftest_draw_order_census.py - no kind of ours, whatever it is and however large, falls outside South Draws Front unless it is on
the named list of what is left out (owner, 2026-12-31: "ALL objects in the game, that south means above always, forever").
Offline, a few seconds: draw_order_census.py --quick over src/, then planted defs that must read red or green. The full census
(inheritance through the vanilla Defs, our patches applied) is draw_order_census.py itself, about 4 min."""
import os
import re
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
        return [x for x in C.quick(d)[1] if "no longer" not in x]


def thing(layer, more="", name="W", parent="", category="Building"):
    return "<ThingDef%s><defName>%s</defName>%s<altitudeLayer>%s</altitudeLayer>%s</ThingDef>" % (
        " ParentName='%s'" % parent if parent else "", name, "<category>%s</category>" % category if category else "", layer, more)


def main():
    try:
        n, faults = C.quick()
    except C.CouldNotLook as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    check("%d ThingDefs of ours: each is ordered, or left out by name or by its kind" % n, not faults, faults[:8])

    # Nothing escapes: a kind of ours that is neither ordered nor on the list is red, of any size.
    red = {
        "a building over people's heads (MoteOverhead) that is not on the list": thing("MoteOverhead"),
        "a building on MetaOverlays": thing("MetaOverlays"),
        "a small building one layer over fire (Blueprint)": thing("Blueprint", "<graphicData><drawSize>0.5</drawSize></graphicData>"),
        "an item on Skyfaller": thing("Skyfaller", category="Item"),
        "a building that takes its category from a vanilla parent": thing("MoteOverhead", parent="BuildingBase", category=""),
        "a kind that names neither a category nor a known parent": thing("MetaOverlays", category=""),
        "a layer that does not exist": thing("Treetops"),
        "a standing thing (its picture is higher than its cells) on a floor layer": thing(
            "Floor", "<size>(2,2)</size><graphicData><drawSize>(4,4)</drawSize></graphicData>"),
        "a plant on MetaOverlays": thing("MetaOverlays", "<plant/>", category=""),
        "an animal off the Pawn layer, over the band": thing("MetaOverlays", "<race/>", category="Pawn"),
        "a kind whose parent of ours sets the layer": "<ThingDef Name='OurBase' ParentName='BuildingBase' Abstract='True'><altitudeLayer>MetaOverlays</altitudeLayer>"
                                                     "</ThingDef><ThingDef ParentName='OurBase'><defName>W</defName></ThingDef>",
    }
    for what, body in red.items():
        got = planted(body)
        check("red: " + what, len(got) == (2 if "OurBase" in body else 1), got)
    green = {
        "a building on Building": thing("Building"),
        "an item on Item": thing("Item", category="Item"),
        "an animal on Pawn": thing("Pawn", "<race/>", category="Pawn"),
        "a fire on PawnState": thing("PawnState", category="Ethereal"),
        "filth on a wall (BuildingOnTop)": thing("BuildingOnTop", category="Filth"),
        "a flat pad on FloorEmplacement": thing("FloorEmplacement", "<size>(3,3)</size><graphicData><drawSize>(3,3)</drawSize></graphicData>"),
        "filth on the floor": thing("Filth", category="Filth"),
        "a mote on MetaOverlays": thing("MetaOverlays", parent="MoteBase", category=""),
        "a skyfaller": thing("Skyfaller", "<skyfaller/>", category="Ethereal"),
        "a projectile": thing("Projectile", "<projectile/>", category="Projectile"),
        "a marker that draws nothing": thing("MetaOverlays", "<drawerType>None</drawerType>"),
        "a plant drawn in real time": thing("LowPlant", "<plant/><drawerType>RealtimeOnly</drawerType>", category=""),
    }
    for what, body in green.items():
        got = planted(body)
        check("green: " + what, not got, got)
    for layer in ("FloorEmplacement", "LowPlant", "Building", "Item", "Skyfaller"):
        check("green: a plant on " + layer, not planted(thing(layer, "<plant><visualSizeRange>2~3</visualSizeRange></plant>", category="")))

    # The list itself: every name on it is a def of ours, stands outside the order, and says why.
    check("each name on the list has a reason", all(len(w) > 20 for w in C.LEFT_OUT_BY_NAME.values()))
    gone = [x for x in faults if "no longer" in x]
    check("no name on the list is stale", not gone, gone)
    name = next(iter(C.LEFT_OUT_BY_NAME))
    keep = C.LEFT_OUT_BY_NAME.pop(name)
    check("a def taken off the list is red", any(name in x for x in C.quick()[1]), name)
    C.LEFT_OUT_BY_NAME[name] = keep

    # The Python twin and the C# leave out the same kinds.
    with open(os.path.join(HERE, "Source", "Band.cs"), encoding="utf-8") as f:
        body = f.read().split("public static bool KindOf(", 1)[1].split("return true;\n        }", 1)[0]
    head = body.split("return false;", 1)[0]
    check("Band.KindOf and the census leave out the same categories",
          set(re.findall(r"ThingCategory\.(\w+)", head)) == set(C.LEFT_OUT_BY_CATEGORY), (re.findall(r"ThingCategory\.(\w+)", head), sorted(C.LEFT_OUT_BY_CATEGORY)))
    check("Band.KindOf and the census leave out the same nodes", set(re.findall(r"def\.(\w+) != null", head)) == set(C.LEFT_OUT_BY_NODE))

    # the judge of the full census, on rows
    row = {"defName": "x", "package": "mandrake.rm.x", "drawer": "MapMeshOnly", "category": "Plant", "nodes": ["plant"], "size": [1, 1], "picture": [1, 1]}
    k = C.kernel_constants()

    def why(**kw):
        return C.judge_one(dict(row, **kw), k)[0]
    check("full census: a ground mat of 1.1 cells is ordered, one of 1.0 lies on the ground",
          [why(layer="FloorEmplacement", cells=c) for c in (1.1, 1.0)] == ["ordered", "left out"])
    check("full census: a 20-cell mushroom on Skyfaller is ordered", why(layer="Skyfaller", cells=20.0) == "ordered")
    old = dict(k, LargePlantMinLayer=None, LargePlantMaxLayer=None, LargeSize=None)
    check("full census: under the rule of before 2026-12-22 the ground mat of 1.1 cells is not",
          C.judge_one(dict(row, layer="FloorEmplacement", cells=1.1), old)[0] != "ordered")
    print(("FAIL: %d check(s)" % len(fails)) if fails else "PASS: the sort reaches every kind of ours that is not left out by name or kind")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
