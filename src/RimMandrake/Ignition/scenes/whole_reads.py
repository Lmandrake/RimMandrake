"""whole_reads.py -- reading helpers the `whole` scene group (sc_ash, sc_whole_fire, sc_air_and_escape) shares and common.py
does not have. Cells are STATION cells; the station frame is common.py's (rd.at, rd.rect), so a scene staged without
common.stage has no frame and every read here is unread, never a read of the wrong cells.

Things by def. A mound, a recovered stack or a Moving Dunes cache is spawned by the game, not staged, so no alias names
it. `things()` reads vanilla def.defName for every thing in a small station rect and keeps the ids (Value.of,
"thing:<id>") of one def: a list reading. A missing thing is then an empty list (the behaviour is missing: the row
FAILs), never an unreadable alias.
"""
import re

import common as K
import surface as S


def num(tid):
    """The trailing id number of a thing id ("thing:Steel1234", "Steel1234", 1234) -> 1234, or None."""
    m = re.search(r"(\d+)\s*$", str(tid))
    return int(m.group(1)) if m else None


def nums(ids):
    return sorted(n for n in (num(i) for i in (ids or [])) if n is not None)


def things(s, rd, key, cell, defname, r=0):
    """The ids of every spawned thing of `defname` in the square of radius r around station cell `cell` (one read_many
    of vanilla def.defName on one tick) -> a list reading under `key`."""
    try:
        vals = s.read_many(rect=rd.rect((cell[0] - r, cell[1] - r, 2 * r + 1, 2 * r + 1)), path="def.defName")
    except Exception as e:   # a refusal or a fault is this reading's state, never an empty list
        return rd.put(key, K.unread("%s: %s" % (type(e).__name__, e)))
    bad = [v for v in vals if getattr(v, "state", "error") not in ("ok", "gone")]
    if bad:
        return rd.put(key, K.unread("%s: %s" % (getattr(bad[0], "state", "error"), getattr(bad[0], "detail", ""))))
    return rd.put(key, K.ok([str(getattr(v, "of", "")) for v in vals
                             if getattr(v, "state", "") == "ok" and getattr(v, "v", None) == defname]))


def mound(s, rd, key, cell, r=1):
    """The ash mound near `cell`: key+".mounds" the RM_AshMound ids in the square, key+".payload" the first mound's
    payloadIds (RM_CompAshMound) or [] when there is no mound."""
    got = things(s, rd, key + ".mounds", cell, "RM_AshMound", r)
    if got["state"] == K.OK and got["v"]:
        return rd.read(key + ".payload", got["v"][0], S.comp(S.BURIAL, "payloadIds"))
    return rd.put(key + ".payload", K.ok([]) if got["state"] == K.OK else got)


def inside(p, rect):
    """Station cell p in the station rect (x, z, w, h)."""
    return p is not None and rect[0] <= p[0] < rect[0] + rect[2] and rect[1] <= p[1] < rect[1] + rect[3]
