#!/usr/bin/env python3
"""selftest_offline.py - offline.py on a small save of ten tiles: what it writes, what it leaves, and what it refuses."""
import base64
import json
import os
import struct
import sys
import tempfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import offline as O  # noqa: E402
import planet as P  # noqa: E402

N = 10
NAMES = {"rivers": {"Creek", "River"}, "roads": {"DirtPath"}, "mutators": {"River", "Dunes", "RUT_Kiln"}}


def near(t):
    return [n for n in (t - 1, t + 1, (t + 5) % N) if 0 <= n < N]


def packed(name, kind, v):
    co = zlib.compressobj(9, zlib.DEFLATED, -15)
    return "<%s>\r\n%s\r\n</%s>" % (name, base64.b64encode(co.compress(struct.pack("<%d%s" % (len(v), kind), *v)) + co.flush()).decode(), name)


def save():
    h = {k: O.assign_short_hashes(v) for k, v in NAMES.items()}
    rows = [packed("tileRiverOriginsDeflate", "i", [1]), packed("tileRiverAdjacencyDeflate", "B", [1]), packed("tileRiverDefDeflate", "H", [h["rivers"]["River"]]),
            packed("tileRoadOriginsDeflate", "i", [7]), packed("tileRoadAdjacencyDeflate", "B", [1]), packed("tileRoadDefDeflate", "H", [h["roads"]["DirtPath"]]),
            packed("tileRiverDistancesDeflate", "B", [0, 1] + [0] * 8), packed("tileFeatureDeflate", "H", [4] * 9 + [65535]),
            packed("tileMutatorTilesDeflate", "i", [1, 2, 8]), packed("tileMutatorDefsDeflate", "H", [h["mutators"]["River"], h["mutators"]["River"], 12345])]
    return ('<save><grid><li Class="SurfaceLayer">%s</li><li Class="OrbitLayer"></li></grid>\r\n<landmarks>\r\n<landmarks>\r\n<keys>\r\n<li>8,0</li>\r\n<li>3,1</li>\r\n</keys>\r\n'
            '<values>\r\n<li>\r\n<def>Oasis</def>\r\n<name>Rock &amp; Water</name>\r\n</li>\r\n<li>\r\n<def>Up</def>\r\n<name>In orbit</name>\r\n</li>\r\n</values>\r\n</landmarks>\r\n</landmarks><rest/></save>'
            % "".join(rows))


def tile(i, **kw):
    return P.Tile(i, "RM_Wastes", region=kw.pop("region", 4), **kw)


BEFORE = {2: tile(2, rivers={1: "River"}, mutators=["River"]), 3: tile(3)}
AFTER = {2: tile(2, rivers={1: "River", 3: "Creek"}, mutators=["River"], dist=1),
         3: tile(3, rivers={2: "Creek"}, mutators=["Dunes", "RUT_Kiln"], landmark=("RUT_Landmark_Kiln", "Salt & Glass", False), region=9)}


def refused(fn, word):
    try:
        fn()
    except O.Refused as e:
        return word in str(e)
    return False


def list_refused(field, value):
    """of_list on a list of one edit that changes a tile and, beside it, a settlement or the name of a region."""
    edit = {"n": 1, "tiles": {"3": [BEFORE[3].line(), AFTER[3].line()]}, "places": [], "regions": []}
    edit[field] = [value]
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "list.jsonl")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(json.dumps({"sitting": "test"}) + "\n" + json.dumps(edit) + "\n")
        return refused(lambda: O.of_list(path), "changes a settlement or the name of a region")


def main():
    bad, text = [], save()
    was = O.state(text, near, NAMES)
    out = O.write(text, BEFORE, AFTER, near, NAMES)
    now = O.state(out, near, NAMES)
    if O.differs(now, AFTER):
        bad.append(O.differs(now, AFTER))
    if any(now[f].get(t, O.EMPTY[f]) != was[f].get(t, O.EMPTY[f]) for f in O.CAN for t in range(N) if t not in AFTER):
        bad.append("a tile that the list does not name has changed")
    if now["mutators"][8] != [12345] or now["landmark"][8] != ("Oasis", "Rock & Water", False) or "In orbit" not in out:
        bad.append("a mark of an unknown name, a landmark or a thing in orbit was lost")
    if out[out.index("</landmarks></landmarks>") if "</landmarks></landmarks>" in out else out.rindex("</landmarks>"):] != text[text.rindex("</landmarks>"):]:
        bad.append("the save after its landmarks has changed")
    if not refused(lambda: O.write(text, {**BEFORE, 3: tile(3, dist=5)}, AFTER, near, NAMES), "not as the list found it"):
        bad.append("a save that is not as the list found it is written")
    if not refused(lambda: O.write(text, BEFORE, {**AFTER, 3: tile(3, elev=7.0)}, near, NAMES), "does not write the elev"):
        bad.append("a change of the height is dropped without a word")
    if not refused(lambda: O.write(text, BEFORE, {3: AFTER[3], 2: BEFORE[2]}, near, NAMES), "does not hold the list"):
        bad.append("a river link with one end is written")
    other = tile(3, rivers={2: "Creek"}, mutators=["Dunes", "RUT_Kiln"], landmark=("RUT_Landmark_Other", "Other", False), region=9)
    if not refused(lambda: O.write(out, AFTER, {**AFTER, 3: other}, near, NAMES), "puts a new landmark"):
        bad.append("a landmark is put over one that stands: the save holds its tile twice")
    if not list_refused("places", [None, {"def": "Settlement", "tile": 3, "faction": "F", "name": "Town"}]):
        bad.append("a list that changes a settlement is taken, and the settlement is dropped without a word")
    if not list_refused("regions", [None, {"uniqueID": 9, "name": "Waste"}]):
        bad.append("a list that changes the name of a region is taken, and the name is dropped without a word")
    print("\n".join("FAIL " + b for b in bad) or "PASS offline.py: writes, leaves and refuses as its head says")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
