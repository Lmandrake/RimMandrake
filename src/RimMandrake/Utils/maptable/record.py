"""record.py - the list of edits: one JSON line for each, kept in git, enough to undo one edit or to do them all again on a
fresh copy of the save.

Line 1 is the head: {"sitting", "base", "base_sha256", "tiles", "at"}. Each other line is one edit:
  n        its number, 1 and up
  at, said when, and the user's words
  does     what was asked, as typed
  tiles    {tile: [line before, line after]}, whole tile states
  places   [[before, after]] settlements, {def, tile, faction, name} or null
  regions  [[before, after]] region labels, or null
  undoes   the number of the edit that this one puts back
  stop     the stop of the tour whose pick made this edit
An undo is one more edit with before and after changed over, so the list only grows, and the whole list folds to one change.
"""
import json
import os

import planet as P

PLACE = ("def", "tile", "faction", "name")
REGION = ("uniqueID", "def", "name", "drawCenter", "drawAngle", "maxDrawSizeInTiles")


class Broken(ValueError):
    pass


def place_row(o):
    return {k: o.get(k) for k in PLACE}


def region_row(r):
    return {k: r.get(k) for k in REGION}


class Record(object):
    def __init__(self, path):
        self.path = path
        self.head, self.edits = None, []
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                rows = [json.loads(l) for l in fh if l.strip()]
            if not rows or "sitting" not in rows[0]:
                raise Broken("%s has no head line" % path)
            self.head, self.edits = rows[0], rows[1:]
            if [e["n"] for e in self.edits] != list(range(1, len(self.edits) + 1)):
                raise Broken("%s: the edit numbers are not 1, 2, 3 ..." % path)

    def _append(self, row):
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())

    def begin(self, **head):
        if self.head:
            raise Broken("%s has begun already" % self.path)
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self._append(head)
        self.head = head

    def add(self, does, said, at, tiles=None, places=(), regions=(), undoes=None, stop=None):
        """tiles = {id: (Tile before, Tile after)}."""
        e = dict(n=len(self.edits) + 1, at=at, said=said or "", does=does,
                 tiles={str(t): [b.line(), a.line()] for t, (b, a) in sorted((tiles or {}).items())},
                 places=[list(x) for x in places], regions=[list(x) for x in regions])
        if undoes:
            e["undoes"] = undoes
        if stop:
            e["stop"] = stop
        self._append(e)
        self.edits.append(e)
        return e

    def undone(self):
        """The numbers of the edits that are taken back now (an undo of an undo puts the first edit back)."""
        out = set()
        for e in reversed(self.edits):
            u = e.get("undoes")
            if u and e["n"] not in out:
                out.add(u)
        return out

    def last_live(self):
        gone = self.undone()
        live = [e["n"] for e in self.edits if e["n"] not in gone and not e.get("undoes")]
        return live[-1] if live else None

    def live_of(self, stop):
        """The edits that the pick of this stop made and that still stand, last first."""
        gone = self.undone()
        return [e["n"] for e in reversed(self.edits) if e.get("stop") == stop and e["n"] not in gone]

    def back(self, n):
        """(tiles {id: (now, then)}, places, regions) that put edit n back."""
        e = self.edits[n - 1]
        return ({int(t): (P.Tile.parse(a), P.Tile.parse(b)) for t, (b, a) in e["tiles"].items()},
                [(a, b) for b, a in reversed(e["places"])], [(a, b) for b, a in reversed(e["regions"])])

    def fold(self):
        """The whole list as one change: {tile: (first before, last after)}, and the places and the regions in order."""
        tiles, places, regions = {}, [], []
        for e in self.edits:
            for t, (b, a) in e["tiles"].items():
                b, a = P.Tile.parse(b), P.Tile.parse(a)
                if b.id in tiles:
                    if tiles[b.id][1] != b:
                        raise Broken("edit %d found tile %d in a state that the edit before it did not leave" % (e["n"], b.id))
                    b = tiles[b.id][0]
                tiles[a.id] = (b, a)
            places += [tuple(x) for x in e["places"]]
            regions += [tuple(x) for x in e["regions"]]
        return {t: ba for t, ba in tiles.items() if ba[0] != ba[1]}, places, regions


def put_back(planet, tiles):
    """What an undo writes: only the fields that the edit changed go back, so a later edit of another field of the same tile stays.
    tiles = {tile: (as the edit left it, as it was before)}. -> ({tile: its new state}, [(tile, field)] that changed again since)."""
    out, again = {}, []
    for t, (left, was) in sorted(tiles.items()):
        s = planet.tiles[t].copy()
        for field, _, old in left.changes(was):
            if getattr(s, field) != getattr(left, field):
                again.append((t, field))
            setattr(s, field, old)
        out[t] = s.copy()
    return out, again


def wrong_ground(planet, tiles):
    """[(tile, [(field, wanted, found)])] where the planet does not hold the state that a change starts from."""
    out = []
    for t, (before, _) in sorted(tiles.items()):
        if t not in planet.tiles:
            out.append((t, [("tile", "on the planet", "not there")]))
        elif planet.tiles[t] != before:
            out.append((t, before.changes(planet.tiles[t])))
    return out
