#!/usr/bin/env python3
"""offline.py - the edits of a list written into a new copy of a save by program, when no game with the planet's mods is free.

    python3 offline.py <save.rws> <list.jsonl> <new save.rws>

It writes these fields of the tiles that the list changes: the mutators, the river and road links, the distance number of a river, the landmark, and the
region that the tile lies in. Every other byte of the save stays. An edit of any other field, of a settlement or of the name of a region is refused by name, for the Map Table in a game does those.
Before it writes, each tile that it changes must be in the save as the list found it, and after it, the new save is read back and must hold what the list
says. Neither the save that it reads nor a save that is there already is written.
The form of the arrays: RimWorld.SurfaceLayer (TilesToRawData, SerializeRoads, SerializeRivers, SerializeMutators).
"""
import argparse
import base64
import html
import os
import re
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import carry  # noqa: E402
import planet as P  # noqa: E402
import record  # noqa: E402
from save_donor_rewrite import assign_short_hashes  # noqa: E402

CAN = {"rivers", "roads", "mutators", "dist", "landmark", "region"}


NONE = 65535          # a tile in no region


class Refused(SystemExit):
    pass


def _get(text, name):
    m = re.search(r"<(%s)>(.*?)</\1>" % name, text, re.S)
    if not m:
        raise Refused("the save has no %s" % name)
    return m


def unpack(text, name, kind):
    raw = zlib.decompress(base64.b64decode(_get(text, name).group(2)), -15)
    return list(struct.unpack("<%d%s" % (len(raw) // struct.calcsize(kind), kind), raw))


def pack(text, name, kind, values):
    m = _get(text, name)
    body, line = m.group(2), "\r\n" if "\r\n" in m.group(2) else "\n"
    co = zlib.compressobj(9, zlib.DEFLATED, -15)
    b = base64.b64encode(co.compress(struct.pack("<%d%s" % (len(values), kind), *values)) + co.flush()).decode()
    wide = len(body.strip().split(line)[0]) or 100
    return text[:m.start(2)] + line + line.join(b[i:i + wide] for i in range(0, len(b), wide)) + line + text[m.end(2):]


def surface(text):
    a = text.index('<li Class="SurfaceLayer">', text.index("<grid>"))
    return a, text.index("<li Class=", a + 1)


def links(text, what, near):
    """[(tile, its neighbour, the hash of the def)] in the order of the save."""
    return [(t, near(t)[k], h) for t, k, h in zip(unpack(text, "tile%sOriginsDeflate" % what, "i"), unpack(text, "tile%sAdjacencyDeflate" % what, "B"),
                                                   unpack(text, "tile%sDefDeflate" % what, "H"))]


def landmarks(text):
    """{tile: (def, name, combo)} of the surface."""
    a, b = carry.block(text, "landmarks")
    keys = re.findall(r"<li>([^<]*)</li>", re.search(r"<keys>(.*?)</keys>", text[a:b], re.S).group(1))
    vals = [v for _, v in carry.entries(re.search(r"<values>.*</values>", text[a:b], re.S).group(0))]
    if len(keys) != len(vals):
        raise Refused("the save has %d places of landmarks and %d landmarks" % (len(keys), len(vals)))
    field = lambda v, tag: html.unescape((re.search(r"<%s>(.*?)</%s>" % (tag, tag), v, re.S) or [None, ""])[1])
    return {int(k.split(",")[0]): (field(v, "def"), field(v, "name"), field(v, "isComboLandmark") == "True") for k, v in zip(keys, vals) if k.endswith(",0")}


def state(text, near, names):
    """The fields of CAN of every tile: {field: {tile: value}}. names is {kind of def: the names that are known}; a hash of none of them stays a number."""
    a, b = surface(text)
    s = text[a:b]
    name = {k: {h: n for n, h in assign_short_hashes(v).items()} for k, v in names.items()}
    out = {"rivers": {}, "roads": {}, "mutators": {}, "dist": dict(enumerate(unpack(s, "tileRiverDistancesDeflate", "B"))), "landmark": landmarks(text),
           "region": {t: -1 if v == NONE else v for t, v in enumerate(unpack(s, "tileFeatureDeflate", "H"))}}
    for field, what in (("rivers", "River"), ("roads", "Road")):
        for x, y, h in links(s, what, near):
            for one, two in ((x, y), (y, x)):
                out[field].setdefault(one, {})[two] = name[field].get(h, h)
    for t, h in zip(unpack(s, "tileMutatorTilesDeflate", "i"), unpack(s, "tileMutatorDefsDeflate", "H")):
        out["mutators"].setdefault(t, []).append(name["mutators"].get(h, h))
    return out


EMPTY = {"rivers": {}, "roads": {}, "mutators": [], "dist": 0, "landmark": None, "region": -1}


def differs(have, want):
    """The first tile of {id: Tile} that the save holds in another state, in words, or None."""
    for t, tile in sorted(want.items()):
        for f in sorted(CAN):
            v = have[f].get(t, EMPTY[f])
            if v != getattr(tile, f):
                return "tile %d has the %s %s, the list says %s" % (t, f, v, getattr(tile, f))


def write(text, before, after, near, names):
    """The text of the save with the tiles of `after` ({id: Tile}) in place of `before`."""
    for t in after:
        other = [f for f, _, _ in before[t].changes(after[t]) if f not in CAN]
        if other:
            raise Refused("tile %d: this program does not write the %s; the Map Table in a game does" % (t, ", ".join(other)))
    wrong = differs(state(text, near, names), before)
    if wrong:
        raise Refused("the save is not as the list found it: " + wrong)
    hashes = {k: assign_short_hashes(v) for k, v in names.items()}
    a, b = surface(text)
    s = text[a:b]
    for field, what in (("rivers", "River"), ("roads", "Road")):
        rows = [r for r in links(s, what, near) if not (r[0] in after and r[1] in after)]
        for t, tile in after.items():
            for n, d in getattr(tile, field).items():
                if n in after and n > t:
                    rows.append((t, n, hashes[field][d]))
        rows.sort(key=lambda r: r[0])
        s = pack(s, "tile%sOriginsDeflate" % what, "i", [r[0] for r in rows])
        s = pack(s, "tile%sAdjacencyDeflate" % what, "B", [list(near(r[0])).index(r[1]) for r in rows])
        s = pack(s, "tile%sDefDeflate" % what, "H", [r[2] for r in rows])
    dist, region = unpack(s, "tileRiverDistancesDeflate", "B"), unpack(s, "tileFeatureDeflate", "H")
    for t, tile in after.items():
        dist[t], region[t] = tile.dist, NONE if tile.region < 0 else tile.region
    s = pack(s, "tileFeatureDeflate", "H", region)
    s = pack(s, "tileRiverDistancesDeflate", "B", dist)
    rows = [r for r in zip(unpack(s, "tileMutatorTilesDeflate", "i"), unpack(s, "tileMutatorDefsDeflate", "H")) if r[0] not in after]
    rows = sorted(rows + [(t, hashes["mutators"][m]) for t, tile in after.items() for m in tile.mutators], key=lambda r: r[0])
    s = pack(pack(s, "tileMutatorTilesDeflate", "i", [r[0] for r in rows]), "tileMutatorDefsDeflate", "H", [r[1] for r in rows])
    text = text[:a] + s + text[b:]
    marked = {t: tile.landmark for t, tile in after.items() if tile.landmark != before[t].landmark}
    if any(before[t].landmark or not lm or lm[2] for t, lm in marked.items()):
        raise Refused("this program puts a new landmark on a tile that has none, and does no other change of landmarks")
    line = "\r\n" if "\r\n" in text else "\n"
    a, b = carry.block(text, "landmarks")
    part, tab = text[a:b], "\t" * 6
    for t, (d, n, _) in marked.items():
        part = re.sub(r"(\s*)</keys>", lambda m: "%s%s<li>%d,0</li>%s</keys>" % (line, tab, t, m.group(1)), part, count=1)
        new = line.join((tab + "<li>", "%s\t<def>%s</def>" % (tab, d), "%s\t<name>%s</name>" % (tab, html.escape(n, quote=False)), tab + "</li>"))
        part = re.sub(r"(\s*)</values>(?!.*</values>)", lambda m: line + new + m.group(1) + "</values>", part, count=1, flags=re.S)
    text = text[:a] + part + text[b:]
    wrong = differs(state(text, near, names), after)
    if wrong:
        raise Refused("the new save does not hold the list: " + wrong)
    return text


def of_list(path):
    """({tile: before}, {tile: after}) of a whole list: the state that its first edit found and the one that its last edit left."""
    before, after = {}, {}
    for e in record.Record(path).edits:
        if e.get("places") or e.get("regions"):
            raise Refused("edit %d changes a settlement or the name of a region: the Map Table in a game does that" % e["n"])
        for t, (x, y) in e["tiles"].items():
            before.setdefault(int(t), P.Tile.parse(x))
            after[int(t)] = P.Tile.parse(y)
    return before, after


def known_names(tiles):
    """The names of the defs that stand on the planet and in the list, by the field that holds them."""
    return {"rivers": {d for t in tiles for d in t.rivers.values()} | set(("Creek", "River", "LargeRiver", "HugeRiver")),
            "roads": {d for t in tiles for d in t.roads.values()} | set(("DirtPath", "DirtRoad", "StoneRoad", "AncientAsphaltRoad", "AncientAsphaltHighway")),
            "mutators": {m for t in tiles for m in t.mutators}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("save", help="the save to copy; it is only read")
    ap.add_argument("list", help="the list of edits of a sitting (world/map_table/*.jsonl)")
    ap.add_argument("new", help="the new save; one that is there already is refused")
    a = ap.parse_args(argv)
    save, lst, new = a.save, a.list, a.new
    import worldgeom
    before, after = of_list(lst)
    with open(save, encoding="utf-8", newline="") as fh:
        text = fh.read()
    geom = worldgeom.Geometry(21872)
    out = write(text, before, after, geom.neighbours, known_names([*before.values(), *after.values()]))
    with open(new, "x", encoding="utf-8", newline="") as fh:
        fh.write(out)
    print("%s: %d tiles of %s written and read back" % (new, len(after), os.path.basename(lst)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
