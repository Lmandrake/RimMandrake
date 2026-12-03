"""whole_reads.py -- reading helpers the `whole` scene group (sc_ash, sc_whole_fire, sc_air_and_escape) shares and common.py
does not have.

Frames. A scene stages in station cells (relative to the station's corner), but a map-sized field index [x,z] and a
read_many rect are MAP cells (scene.py read_many: "rect is (x, z, w, h) in map cells"). Frame turns one into the other
from the cell the game reports for one staged anchor (the stage Cast: alias -> Made with .cell in map cells). Against an
offline fake that reports nothing the origin is (0, 0).

Things by def. A mound, a recovered stack or a Moving Dunes cache is spawned by the game, not staged, so no alias names
it. `things()` reads vanilla def.defName for every thing in a small rect and keeps the ids (Value.of, "thing:<id>") of one
def: a list reading. A missing thing is then an empty list (the behaviour is missing: the row FAILs), never an
unreadable alias.
"""
import re

import common as K
import surface as S


class Frame(object):
    def __init__(self, cast=None, anchor=None, rel=None):
        self.o = (0, 0)
        try:
            made = (cast or {}).get(anchor)
            cell = getattr(made, "cell", None)
            if isinstance(cell, (tuple, list)) and len(cell) >= 2 and rel is not None:
                self.o = (int(cell[0]) - rel[0], int(cell[1]) - rel[1])
        except (AttributeError, TypeError, ValueError):
            self.o = (0, 0)

    def at(self, c):
        return (self.o[0] + c[0], self.o[1] + c[1])

    def rect(self, c, r=0, w=None, h=None):
        """-> the map rect (x, z, w, h): the (2r+1)^2 square around station cell c, or w x h from c when given."""
        x, z = self.at(c)
        if w is not None:
            return (x, z, w, h)
        return (x - r, z - r, 2 * r + 1, 2 * r + 1)

    def rel(self, v):
        """A positionInt reading's value ("x,y,z", as the scene library reads an IntVec3) -> station (x, z), or None."""
        try:
            if isinstance(v, str):
                p = [int(float(t)) for t in v.strip("() ").split(",")]
                x, z = (p[0], p[2]) if len(p) == 3 else (p[0], p[1])
            elif isinstance(v, (list, tuple)) and len(v) >= 2:
                x, z = (int(v[0]), int(v[2])) if len(v) == 3 else (int(v[0]), int(v[1]))
            else:
                return None
        except (TypeError, ValueError, IndexError):
            return None
        return (x - self.o[0], z - self.o[1])


def num(tid):
    """The trailing id number of a thing id ("thing:Steel1234", "Steel1234", 1234) -> 1234, or None."""
    m = re.search(r"(\d+)\s*$", str(tid))
    return int(m.group(1)) if m else None


def nums(ids):
    return sorted(n for n in (num(i) for i in (ids or [])) if n is not None)


def things(s, rd, key, frame, cell, defname, r=0):
    """The ids of every spawned thing of `defname` in the square of radius r around station cell `cell` (one read_many
    of vanilla def.defName on one tick) -> a list reading under `key`."""
    try:
        vals = s.read_many(rect=frame.rect(cell, r), path="def.defName")
    except Exception as e:   # a refusal or a fault is this reading's state, never an empty list
        return rd.put(key, K.unread("%s: %s" % (type(e).__name__, e)))
    bad = [v for v in vals if getattr(v, "state", "error") not in ("ok", "gone")]
    if bad:
        return rd.put(key, K.unread("%s: %s" % (getattr(bad[0], "state", "error"), getattr(bad[0], "detail", ""))))
    return rd.put(key, K.ok([str(getattr(v, "of", "")) for v in vals
                             if getattr(v, "state", "") == "ok" and getattr(v, "v", None) == defname]))


def mound(s, rd, key, frame, cell, r=1):
    """The ash mound near `cell`: key+".mounds" the RM_AshMound ids in the square, key+".payload" the first mound's
    payloadIds (RM_CompAshMound) or [] when there is no mound."""
    got = things(s, rd, key + ".mounds", frame, cell, "RM_AshMound", r)
    if got["state"] == K.OK and got["v"]:
        return rd.read(key + ".payload", got["v"][0], S.comp(S.BURIAL, "payloadIds"))
    return rd.put(key + ".payload", K.ok([]) if got["state"] == K.OK else got)


def pos(rd, key, frame, alias):
    """A pawn's or thing's cell now, as a station cell (x, z) under `key` (vanilla positionInt)."""
    got = rd.read(key, alias, "positionInt")
    if got["state"] == K.OK:
        rel = frame.rel(got["v"])
        return rd.put(key, K.ok(list(rel)) if rel is not None else K.unread("positionInt %r is not a cell" % (got["v"],)))
    return got


def cells_at(rd, key, field, frame, cells):
    """rd.cells over station cells (map-sized Ignition fields are indexed in map cells)."""
    return rd.cells(key, field, [frame.at(c) for c in cells])


def field_at(rd, key, field, frame, cell):
    return rd.map_field(key, field, frame.at(cell))


def inside(p, rect):
    """Station cell p in the station rect (x, z, w, h)."""
    return p is not None and rect[0] <= p[0] < rect[0] + rect[2] and rect[1] <= p[1] < rect[1] + rect[3]
