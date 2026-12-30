"""planet.py - the planet as the Map Table sees it: tiles, settlements and regions, read from one dump of the running game.

A tile is one line of `jawa/world_state_get` (the format is in bridgetools/JawaBench.BridgeTools/JawaBenchWorldStateCore.cs).
Nothing here talks to the game (game.py does) and nothing here decides what is right (promises.py does).
"""
import csv
import gzip
import heapq
import json
import math
import os
import sys
import urllib.parse

UTILS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if UTILS not in sys.path:
    sys.path.insert(0, UTILS)

HILLS = ("undefined", "flat", "small hills", "large hills", "mountains", "impassable")
SCALD, GREY, TWILIGHT, CHILL = "RM_TheScald", "RM_GreySea", "RM_TwilightSea", "RM_TheChill"
SEAS = frozenset((SCALD, GREY, TWILIGHT, CHILL))
# What makes the local map of a tile hold the river that the globe shows (the game's TileMutatorWorker_River and its kinds): with
# none of these a map of a river tile has no river, and with one of these on a tile without a river the map fails.
RIVER_MARKS = ("River", "Headwater", "RiverConfluence", "RiverIsland", "RiverDelta", "VEE_SulfuricRiver", "VEE_ContaminatedRiver")
COMPARED = ("arc", "elev", "hills", "heat", "rain", "pollution")
NUMBERS = ("elev", "heat", "rain", "swamp", "pollution")
FIELDS = ("biome", "elev", "hills", "heat", "rain", "swamp", "pollution", "dist", "rivers", "roads", "mutators", "landmark", "region")


class BadLine(ValueError):
    pass


def _esc(s):
    return urllib.parse.quote(s, safe="-_.~")


def _num(v):
    r = repr(float(v))
    return r[:-2] if r.endswith(".0") else r


def _links_in(s):
    out = {}
    for part in filter(None, s.split(";")):
        n, d = part.split(":")
        out[int(n)] = urllib.parse.unquote(d)
    return out


class Tile(object):
    """One tile. rivers and roads are {neighbour: def}; landmark is None or (def, name, combo); region is a feature id or -1."""
    __slots__ = ("id",) + FIELDS

    def __init__(self, id, biome, elev=100.0, hills=1, heat=20.0, rain=0.0, swamp=0.0, pollution=0.0, dist=0, rivers=None,
                 roads=None, mutators=None, landmark=None, region=-1):
        self.id, self.biome, self.elev, self.hills, self.heat, self.rain = id, biome, elev, hills, heat, rain
        self.swamp, self.pollution, self.dist = swamp, pollution, dist
        self.rivers, self.roads, self.mutators = dict(rivers or {}), dict(roads or {}), list(mutators or [])
        self.landmark, self.region = landmark, region

    @classmethod
    def parse(cls, line):
        f = line.strip().split("|")
        if len(f) != 14:
            raise BadLine("a tile line has 14 fields, this one %d: %.80s" % (len(f), line))
        lm = None
        if f[12]:
            d, n, c = f[12].split(":")
            lm = (urllib.parse.unquote(d), urllib.parse.unquote(n), c == "1")
        try:
            return cls(int(f[0]), urllib.parse.unquote(f[1]), float(f[2]), int(f[3]), float(f[4]), float(f[5]), float(f[6]),
                       float(f[7]), int(f[8]), _links_in(f[9]), _links_in(f[10]),
                       [urllib.parse.unquote(m) for m in f[11].split(";") if m], lm, int(f[13]))
        except ValueError as e:
            raise BadLine("%s: %.80s" % (e, line))

    def line(self):
        links = lambda d: ";".join("%d:%s" % (n, _esc(v)) for n, v in d.items())
        lm = "%s:%s:%d" % (_esc(self.landmark[0]), _esc(self.landmark[1]), self.landmark[2]) if self.landmark else ""
        return "|".join((str(self.id), _esc(self.biome), _num(self.elev), str(self.hills), _num(self.heat), _num(self.rain),
                         _num(self.swamp), _num(self.pollution), str(self.dist), links(self.rivers), links(self.roads),
                         ";".join(map(_esc, self.mutators)), lm, str(self.region)))

    def copy(self):
        return Tile(self.id, *(getattr(self, f) for f in FIELDS))

    def __eq__(self, o):
        return isinstance(o, Tile) and self.id == o.id and all(getattr(self, f) == getattr(o, f) for f in FIELDS)

    __hash__ = None

    def changes(self, after):
        """[(field, before, after)] for a person to read."""
        return [(f, getattr(self, f), getattr(after, f)) for f in FIELDS if getattr(self, f) != getattr(after, f)]


class Planet(object):
    """tiles {id: Tile}; places [settlement and other object rows]; regions {id: row}; geom gives neighbours() and .vec."""

    def __init__(self, tiles, places=(), regions=(), geom=None, dry=SEAS):
        self.tiles = tiles
        self.dry = frozenset(dry)          # the biomes that let no river show: the game hides the river links of their tiles
        self.places = list(places)
        self.regions = {r["uniqueID"]: r for r in regions}
        if geom is None:
            import worldgeom
            geom = worldgeom.Geometry(len(tiles))
        self.geom = geom
        self._nb = {}

    @classmethod
    def from_lines(cls, lines, places=(), regions=(), geom=None, dry=SEAS):
        tiles = {}
        for l in lines:
            if l.strip():
                t = Tile.parse(l)
                tiles[t.id] = t
        return cls(tiles, places, regions, geom, dry)

    def with_tiles(self, changed):
        """The same planet with some tiles replaced (the original is untouched)."""
        p = Planet(dict(self.tiles), self.places, self.regions.values(), self.geom, self.dry)
        p.tiles.update(changed)
        p._nb = self._nb
        return p

    def shows_river(self, t, tile=None):
        s = tile or self.tiles[t]
        return bool(s.rivers) and s.biome not in self.dry

    def near(self, t):
        if t not in self._nb:
            self._nb[t] = [int(n) for n in self.geom.neighbours(t)]
        return self._nb[t]

    def arc(self, t):
        """Degrees from the point under the sun. The terminator is 90."""
        return math.degrees(math.acos(max(-1.0, min(1.0, float(self.geom.vec[t][0])))))

    def ring(self, t, hops):
        seen, edge = {t}, [t]
        for _ in range(hops):
            edge = [n for e in edge for n in self.near(e) if n not in seen]
            seen.update(edge)
        return sorted(seen)

    def region_name(self, t):
        r = self.regions.get(self.tiles[t].region)
        return r["name"] if r else None

    def places_at(self, t):
        return [p for p in self.places if p["tile"] == t]

    def river(self, t):
        """Every tile joined to t by river links."""
        seen, todo = {t}, [t]
        while todo:
            for n in self.tiles[todo.pop()].rivers:
                if n not in seen:
                    seen.add(n)
                    todo.append(n)
        return seen

    def rivers(self):
        """The rivers as sets of tiles."""
        left, out = {t for t, s in self.tiles.items() if s.rivers}, []
        while left:
            r = self.river(min(left))
            left -= r
            out.append(r)
        return out

    def downstream(self, t):
        """(neighbours the water comes from, neighbours the water goes to): the higher distance is upstream."""
        me = self.tiles[t]
        up = [n for n in me.rivers if self.tiles[n].dist > me.dist]
        down = [n for n in me.rivers if self.tiles[n].dist < me.dist]
        return up, down

    def route(self, a, b, step):
        """The cheapest path a..b, step(from, to) = cost or None for 'never'. None when no path exists."""
        best, came, heap = {a: 0.0}, {}, [(0.0, a)]
        while heap:
            c, t = heapq.heappop(heap)
            if t == b:
                path = [b]
                while path[-1] != a:
                    path.append(came[path[-1]])
                return path[::-1]
            if c > best[t]:
                continue
            for n in self.near(t):
                s = step(t, n)
                if s is not None and c + s < best.get(n, math.inf):
                    best[n], came[n] = c + s, t
                    heapq.heappush(heap, (c + s, n))
        return None

    # ---- naming tiles in words -------------------------------------------------------------------------------------
    def select(self, words, here=None):
        """Tile ids from what a person says: `here`, `here+2` (two rings round it), `11943`, `11943+1`, `3-9`,
        `region:Dune Sea`, `biome:RM_Wastes`, `mutator:VEE_Cenotes`, `landmark:Cavern`, `all`, or a number of the tile with > or <:
        `arc>90`, `elev<200`, `hills>3`, `heat<-5`, `rain>0`, `pollution>0`.
        A comma joins sets; `&` keeps what is in both, and `!` before a set means every tile that is not in it. Order of the first naming is kept (a river path needs it)."""
        out = []
        for part in words.split(","):
            sets = [self._one(p.strip(), here) for p in part.split("&")]
            for t in sets[0]:
                if all(t in s for s in map(set, sets[1:])) and t not in out:
                    out.append(t)
        if not out:
            raise ValueError("no tile matches '%s'" % words)
        return out

    def _one(self, w, here):
        if w.startswith("!"):
            gone = set(self._one(w[1:].strip(), here))
            return [t for t in sorted(self.tiles) if t not in gone]
        kind, _, val = w.partition(":")
        if w == "all":
            return sorted(self.tiles)
        if val:
            v = val.strip().lower()
            test = {"region": lambda t: (self.region_name(t) or "").lower() == v, "biome": lambda t: self.tiles[t].biome.lower() == v,
                    "mutator": lambda t: v in (m.lower() for m in self.tiles[t].mutators),
                    "landmark": lambda t: bool(self.tiles[t].landmark) and v in (self.tiles[t].landmark[0].lower(), self.tiles[t].landmark[1].lower()),
                    "place": lambda t: any((p.get("name") or "").lower() == v for p in self.places_at(t))}.get(kind.strip().lower())
            if test is None:
                raise ValueError("unknown kind of tile set '%s'" % kind)
            return [t for t in sorted(self.tiles) if test(t)]
        for sign in "><":
            field, found, lim = w.partition(sign)
            if found:
                field, lim = field.strip().lower(), float(lim)
                if field not in COMPARED:
                    raise ValueError("a tile has no number '%s'; it has %s" % (field, ", ".join(COMPARED)))
                of = self.arc if field == "arc" else lambda t: getattr(self.tiles[t], field)
                return [t for t in sorted(self.tiles) if (of(t) > lim if sign == ">" else of(t) < lim)]
        base, _, hops = w.partition("+")
        if base == "here":
            if here is None:
                raise ValueError("nothing is selected on the planet: ask for a click on the tile, or give its number")
            t = here
        elif "-" in base:
            a, b = map(int, base.split("-"))
            return [t for t in range(a, b + 1) if t in self.tiles]
        else:
            t = int(base)
        if t not in self.tiles:
            raise ValueError("tile %s is not on the planet" % t)
        return self.ring(t, int(hops)) if hops else [t]


def read_dump(folder):
    """A planet from a dump folder of game.py (states.txt, places.json, regions.json). A dump kept in git has states.txt.gz."""
    path = os.path.join(folder, "states.txt")
    with (open(path, encoding="utf-8") if os.path.exists(path) else gzip.open(path + ".gz", "rt", encoding="utf-8")) as fh:
        lines = fh.read().splitlines()
    rows = []
    for name in ("places.json", "regions.json"):
        with open(os.path.join(folder, name), encoding="utf-8") as fh:
            rows.append(json.load(fh))
    dry = os.path.join(folder, "dry.json")
    if os.path.exists(dry):
        with open(dry, encoding="utf-8") as fh:
            return Planet.from_lines(lines, *rows, dry=json.load(fh))
    return Planet.from_lines(lines, *rows)


def tiles_of_csv(path):
    """{tile: biome} of a paint plan: a CSV with the columns tile and biome."""
    with open(path, encoding="utf-8") as fh:
        return {int(r["tile"]): r["biome"].strip() for r in csv.DictReader(fh)}
