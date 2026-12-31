"""needs.py - what each landmark and each tile mutator needs of its tile, and which marks of a planet are not true.

The table is mark_needs.csv, one row for each kind. Its columns:
  type, kind  landmark or mutator, and the defName          stays     no: this kind leaves the planet; `why` says who said so
  biomes      any, land (every biome but the four seas), or the biomes that may hold it, apart by ;
  hills       from-to: 1 flat, 2 small hills, 3 large hills, 4 mountains, 5 impassable
  sea         beside: a neighbour is sea; none: the tile and its neighbours are land; water: sea, or beside it
  river       yes, none                                      heat      from..to, degrees C, the yearly mean of the tile
  shape       what the neighbours make of the tile (build.py: shapes_of; the sun: the arc from the point under it)
  group, rank Two mutators of one group do not stand together (the game drops the one of the lower rank when it adds the other)
  over        a group that goes when it stands beside this one not_with  kinds beside which this one goes
  carries     of a landmark: the tile holds one of these mutators, or the picture stands over nothing
The limits are those of the game's own defs, and the homes are those of the plan (design/specs/2026-12-30-marks-and-landforms).
A kind with no row is a fault: whoever adds a kind says what it needs.
"""
import csv
import functools
import os
import sys

import planet as P

HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "mark_needs.csv")
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
PLAN = os.path.join(REPO, "design", "specs", "2026-12-30-marks-and-landforms")
SUN = {"more": lambda arc: arc < 60.0, "less": lambda arc: arc > 90.0}
COAST = {"bay": "Bay", "peninsula": "Peninsula", "island": "RM_LoneIsland", "broken coast": "Archipelago"}
RELIEF = {"cliffs": "Cliffs", "valley": "Valley", "hollow": "Hollow", "basin": "Basin", "plateau": "Plateau"}
LISTS = ("biomes", "group", "over", "not_with", "carries")


@functools.lru_cache(maxsize=1)
def table():
    """{(type, kind): its row}, the lists split."""
    out = {}
    with open(TABLE, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            for k in LISTS:
                r[k] = tuple(filter(None, r[k].split(";")))
            r["hills"] = tuple(int(x) for x in (r["hills"].split("-") * 2)[:2]) if r["hills"] else (0, 9)
            r["heat"] = tuple(float(x) for x in r["heat"].split("..")) if r["heat"] else (-999.0, 999.0)
            r["rank"] = int(r["rank"] or 0)
            if (r["type"], r["kind"]) in out:
                raise ValueError("%s has two rows for %s %s" % (TABLE, r["type"], r["kind"]))
            out[r["type"], r["kind"]] = r
    return out


class Ground(object):
    """One planet, and what the neighbours of each tile make of it."""

    def __init__(self, p):
        if PLAN not in sys.path:
            sys.path.append(PLAN)
        import build
        self.p, self.w = p, build.World(p)
        self.shapes = build.shapes_of(self.w)

    def beside_sea(self, t):
        return any(self.p.tiles[n].biome in P.SEAS for n in self.p.near(t))

    def lacks(self, kind, t):
        """What the tile lacks for this mutator, in words; None when the mutator is true there. Its companions are not looked at (see `clash`)."""
        r, s, p = table().get(("mutator", kind)), self.p.tiles[t], self.p
        if r is None:
            return "no row of mark_needs.csv says what it needs"
        if r["stays"] == "no":
            return r["why"]
        sea = s.biome in P.SEAS
        if sea and r["biomes"] == ("land",):
            return "a thing of the land in a sea"
        if r["biomes"] not in (("any",), ("land",)) and s.biome not in r["biomes"]:
            return "%s is not its ground" % s.biome
        if not r["hills"][0] <= s.hills <= r["hills"][1]:
            return "it does not stand on %s" % P.HILLS[s.hills]
        if not r["heat"][0] <= s.heat <= r["heat"][1]:
            return "%.0f degrees" % s.heat
        if r["sea"]:
            beside = self.beside_sea(t)
            if r["sea"] == "beside" and (sea or not beside) or r["sea"] == "water" and not (sea or beside):
                return "no sea beside it"
            if r["sea"] == "none" and (sea or beside):
                return "a sea beside it"
        if r["river"] and p.shows_river(t) != (r["river"] == "yes"):
            return "no river" if r["river"] == "yes" else "a river"
        if r["shape"]:
            what, want = r["shape"].split(":")
            if what == "sun":
                fits = SUN[want](p.arc(t))
            else:
                fits = t in self.shapes[what] if what == "bad_river" else self.shapes[what].get(t) == want
            if not fits:
                return "the tile is no %s" % (want or what) if what in ("coast", "relief", "bad_river") else "the %s of the tile is another" % what
        return None


def clash(kinds, keep=()):
    """{kind: the companion that it cannot stand beside} for the mutators of one tile: of each pair the one that has to go.
    A kind of `keep` (the plan's own mark) wins from every other."""
    tab = table()
    row = lambda k: tab.get(("mutator", k)) or dict(group=(), over=(), not_with=(), rank=0)
    out = {}
    for a in kinds:
        for b in kinds:
            if b in row(a)["not_with"]:
                if a not in keep:
                    out[a] = b
                elif b not in keep:
                    out[b] = a
    strong = sorted((k for k in kinds if k not in out), key=lambda k: (k not in keep, not row(k)["over"], -row(k)["rank"], kinds.index(k)))
    for i, a in enumerate(strong):
        if a in out:
            continue
        for b in strong[i + 1:]:
            under = set(row(b)["group"]) & (set(row(a)["group"]) | set(row(a)["over"]))
            over_kept = a in keep and b not in keep and set(row(b)["over"]) & set(row(a)["group"])
            if b not in out and (under or over_kept):
                out[b] = a
    return out


def untrue(g, t, s=None, keep=()):
    """[(type, kind, why)] for each mark of tile t that is not true there. s: the state of the tile, else as the planet has it."""
    s = s or g.p.tiles[t]
    bad = [("mutator", m, why) for m in s.mutators for why in [g.lacks(m, t)] if why]
    gone = {k for _, k, _ in bad}
    bad += [("mutator", b, "it cannot stand beside %s" % a) for b, a in clash([m for m in s.mutators if m not in gone], keep).items()]
    if s.landmark:
        r, gone = table().get(("landmark", s.landmark[0])), {k for _, k, _ in bad}
        if r is None:
            bad.append(("landmark", s.landmark[0], "no row of mark_needs.csv says what it needs"))
        elif r["stays"] == "no":
            bad.append(("landmark", s.landmark[0], r["why"]))
        elif not any(m in s.mutators and m not in gone for m in r["carries"]):
            bad.append(("landmark", s.landmark[0], "nothing on the tile is what it shows (%s)" % ", ".join(r["carries"])))
    return bad


def true_shape(g, t, group):
    """The mutator that the ground itself asks for in this group: the shape of the coast, of the relief or of the river. None: nothing."""
    if group == "River":
        return g.shapes["river"].get(t)
    if group == "Coast":
        c = g.shapes["coast"].get(t)
        return c and COAST.get(c, "RM_SeaCoast")
    r = g.shapes["relief"].get(t)
    return r and RELIEF.get(r, "Mountain")


def mend(g, keep):
    """{tile: its new state}: each mark that is not true goes. Where the shape of a coast, a mountain or a river was wrong, the tile gets the
    shape that its neighbours make, so that the map of a shore keeps its sea; a shore with no mark of a shore gets one too. keep: {tile: the
    mutators of the plan's own marks there}; when one of those is not true the planet cannot be mended here, and the plan has to place it again:
    SystemExit names it."""
    tab, out, wrong = table(), {}, []
    for t, was in g.p.tiles.items():
        mine = keep.get(t, ())
        bad = untrue(g, t, keep=mine)
        held = lambda group, kinds: any(group in tab["mutator", k]["group"] for k in kinds if ("mutator", k) in tab)
        bare = g.shapes["coast"].get(t) and not held("Coast", was.mutators)      # the game gives such a shore its mark at each load
        if not bad and not bare:
            continue
        wrong += [(t, k, why) for typ, k, why in bad if k in mine or typ == "landmark" and mine]
        s = was.copy()
        gone = {k for typ, k, _ in bad if typ == "mutator"}
        s.mutators = [m for m in s.mutators if m not in gone]
        if any(typ == "landmark" for typ, _, _ in bad):
            s.landmark = None
        for group in ("Coast", "Mountain", "River"):
            want = true_shape(g, t, group)
            if want and (held(group, gone) or group == "Coast") and not held(group, s.mutators) and g.lacks(want, t) is None and want not in clash(s.mutators + [want], mine):
                s.mutators.append(want)
        if s != was:
            out[t] = s
    if wrong:
        raise SystemExit("%d marks of the plan are not true of their tile: %s" % (len(wrong), "; ".join("tile %d %s: %s" % w for w in wrong[:20])))
    return out
