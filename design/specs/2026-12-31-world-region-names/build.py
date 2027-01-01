#!/usr/bin/env python3
"""build.py - the named regions of the planet, made from the planet as it is: which tiles each name holds, and where its letters lie.

    python3 build.py [--planet <dump folder>] [--out <folder>] [--maps <folder>]

regions.csv is written by hand: one row for each name, with the rule that picks its tiles from what the planet holds (biome, height,
hills, distance from the sun point, place). This program applies the rules to a dump of the planet and writes
  region_tiles.csv   tile, region                     every tile of the planet
  labels.json        for each name: kind, tier, tiles, the three points of the line of its letters, the height of a letter
  names.xml          the same for the mod: the game draws the letters from it. With --mod it goes to BiomesShell/WorldNames/ and not to --out
No game is needed. After a repaint of the planet run it again on the new dump: a name follows its rule.

A rule is terms joined by " & ". A row takes a tile that no earlier row took.
  biome:A|B      the biome (without RM_ or RUT_)        hills:>=4   elev:>=4000   arc:20..40 (degrees from the point under the sun)
  lat:-15..15    lon:-70..-50 (east is +, the sun point is 0)       near:<biome>:<n> (n tiles or fewer from a tile of that biome)
  ring:<tile>:<n> (the tile and n rings round it)
  lane:36,0>0,56:11 (at most 11 degrees to each side of the great circle through latitude 36, longitude 0 and latitude 0, longitude 56:
                     the ground under one orbit)
"""
import argparse
import collections
import csv
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path[:0] = [os.path.join(ROOT, "src", "RimMandrake", "Utils", "maptable"), os.path.join(ROOT, "src", "RimMandrake", "Utils")]

PLANET = os.path.join(ROOT, "world", "map_table", "planet_real_2026-12-31")
KINDS = ("sea", "sand", "land", "wood", "range", "ice", "dark", "summit")
SEA_KINDS = ("sea",)
MIN_PART = 6                 # a part of a region with fewer tiles goes to the region round it
# The letters. A height is in tile widths. A tier says from how far a name is read: 1 the whole globe, 2 the middle, 3 close.
TIER_HEIGHT = {1: (1.6, 2.0), 2: (0.9, 1.4), 3: (0.5, 0.8)}      # least and most height of a letter; over two tiles a name is in the way
SMALL = 0.78                 # a small capital against a capital (RM_WorldNamesKernel.SmallCapital)
LETTERS = os.path.join(ROOT, "src", "RimMandrake", "BiomesShell", "WorldNames", "letters.xml")
NIGHT_FROM = 86.0            # degrees from the point under the sun: a name whose middle lies farther stands on dark ground and takes light ink
NIGHT_FROM_OF = {"sea": 75.0}     # ... and water sooner: the water of the long dusk is painted deep blue before the land goes dark
BRIGHT_FROM = 0.46           # ground.csv: ground this bright (0 black, 1 white) takes dark ink, darker ground light ink; the middle between the two inks
GROUND = os.path.join(HERE, "ground.csv")      # the brightness of the painted ground beside each name, read in the game by ground.py
DARK_KINDS = ("wood", "range", "summit", "dark")     # painted dark in any light: dark ink on the red ranges and the woods could not be read (seen in the game)
MOST_SPREAD = 1.0            # the most that the gaps between letters open, in letter heights: wider, and "THE KILN" was eight letters, not a name (seen in the game)
MOST_SPREAD_OF = {"sea": 0.24}   # ... and of an italic name: its letters far apart are spelled out, not read (the picture judge on "Twilight Sea")
SHARE = 0.72                 # the share of the free line that a name takes
SHARE_OF = {"sea": 0.55}     # ... and the name of a sea: it keeps clear of its shores (two picture judges on "The Scald")
AIM_SPREAD = {"sea": 0.16}   # the gap that a name is set with where its land gives the room, in letter heights; italic stands closer
AIM_CAPITALS = 0.38          # ... and capitals stand apart, as on an engraved map


def short(biome):
    return biome.replace("RM_", "").replace("RUT_", "")


class Land(object):
    """The planet with what a rule asks of a tile."""

    def __init__(self, p):
        self.p, self.g = p, p.geom
        self.ids = sorted(p.tiles)
        self.vec = {t: tuple(self.g.vec[t]) for t in self.ids}
        self.arc = {t: math.degrees(math.acos(max(-1.0, min(1.0, v[0])))) for t, v in self.vec.items()}
        self.lat = {t: math.degrees(math.asin(max(-1.0, min(1.0, v[1])))) for t, v in self.vec.items()}
        self.lon = {t: math.degrees(math.atan2(v[2], v[0])) for t, v in self.vec.items()}
        self.nb = {t: [n for n in self.g.neighbours(t) if n in p.tiles] for t in self.ids}
        self._near = {}
        self.tile_arc = math.radians(self.g.mean_tile_arc() if callable(self.g.mean_tile_arc) else self.g.mean_tile_arc)

    def near(self, biome):
        """{tile: tiles to the nearest tile of the biome}."""
        if biome not in self._near:
            d = {t: 0 for t in self.ids if short(self.p.tiles[t].biome) == biome}
            q = collections.deque(d)
            while q:
                a = q.popleft()
                for n in self.nb[a]:
                    if n not in d:
                        d[n] = d[a] + 1
                        q.append(n)
            self._near[biome] = d
        return self._near[biome]

    def rings(self, tile, n):
        seen, edge = {tile}, [tile]
        for _ in range(n):
            edge = [m for a in edge for m in self.nb[a] if m not in seen and not seen.add(m)]
        return seen


def _span(text):
    lo, hi = text.split("..")
    return float(lo), float(hi)


def _place(lat, lon):
    lat, lon = math.radians(lat), math.radians(lon)
    return (math.cos(lat) * math.cos(lon), math.sin(lat), math.cos(lat) * math.sin(lon))


def term(land, text):
    """One term of a rule -> a test of a tile."""
    key, _, val = text.strip().partition(":")
    p = land.p
    if key == "biome":
        want = set(val.split("|"))
        return lambda t: short(p.tiles[t].biome) in want
    if key in ("hills", "elev"):
        if not val.startswith((">=", "<=")):
            raise ValueError("'%s' needs >= or <=" % text)
        n, up = float(val[2:]), val.startswith(">=")
        return lambda t: (getattr(p.tiles[t], key) >= n) if up else (getattr(p.tiles[t], key) <= n)
    if key in ("arc", "lat", "lon"):
        lo, hi = _span(val)
        field = getattr(land, key)
        if key == "lon" and lo > hi:                      # a span over the line at the back of the planet: lon:150..-150
            return lambda t: field[t] >= lo or field[t] <= hi
        return lambda t: lo <= field[t] <= hi
    if key == "near":
        biome, n = val.rsplit(":", 1)
        d = land.near(biome)
        return lambda t: d.get(t, 10 ** 9) <= int(n)
    if key == "ring":
        tile, n = val.split(":")
        inside = land.rings(int(tile), int(n))
        return lambda t: t in inside
    if key == "lane":
        way, half = val.rsplit(":", 1)
        a, b = (_place(*map(float, x.split(","))) for x in way.split(">"))
        pole = _unit((a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]))
        most = math.sin(math.radians(float(half)))
        return lambda t: abs(_dot(land.vec[t], pole)) <= most
    raise ValueError("a rule has no term '%s'" % text)


def read_rows(path):
    """The rows of regions.csv. A row with a name that stands above and no kind adds tiles to that name (its rule is one more way in)."""
    with open(path, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    first = {}
    for r in rows:
        if r["name"] in first and not r["kind"]:
            for k in ("kind", "tier", "why", "source"):
                r[k] = first[r["name"]][k]
            r["more"] = True
            continue
        if r["name"] in first:
            raise ValueError("%s stands twice with a kind: leave the kind of the second row empty" % r["name"])
        r["tier"], r["more"] = int(r["tier"]), False
        if r["kind"] not in KINDS:
            raise ValueError("%s: no kind '%s'" % (r["name"], r["kind"]))
        if not r["why"].strip():
            raise ValueError("%s has no line of why" % r["name"])
        if r["source"] not in ("lore", "kept", "new"):
            raise ValueError("%s: source is lore, kept or new" % r["name"])
        first[r["name"]] = r
    return rows


def parts_of(land, tiles):
    """The connected parts of a set of tiles, the largest first."""
    tiles, out = set(tiles), []
    while tiles:
        a = tiles.pop()
        part, stack = [a], [a]
        while stack:
            for n in land.nb[stack.pop()]:
                if n in tiles:
                    tiles.discard(n)
                    part.append(n)
                    stack.append(n)
        out.append(part)
    return sorted(out, key=lambda c: (-len(c), min(c)))


def assign(land, rows):
    """{tile: name}. Each row takes the tiles of its rule that are free; small parts and free tiles join the region beside them."""
    import planet as P
    p, region = land.p, {}
    kind = {r["name"]: r["kind"] for r in rows}
    for r in rows:
        tests = [term(land, x) for x in r["rule"].split("&")]
        for t in land.ids:
            if t not in region and all(f(t) for f in tests):
                region[t] = r["name"]
    sea = lambda t: p.tiles[t].biome in P.SEAS
    by = collections.defaultdict(list)
    for t, n in region.items():
        by[n].append(t)
    for n, tiles in by.items():
        for part in parts_of(land, tiles)[1:]:
            if len(part) < MIN_PART and kind[n] != "summit":
                for t in part:
                    del region[t]
    free = [t for t in land.ids if t not in region]
    while free:                                       # a free tile takes the name that most of its named neighbours of its own element carry
        took, left = {}, []
        for t in free:
            votes = collections.Counter(region[n] for n in land.nb[t]
                                        if n in region and (kind[region[n]] in SEA_KINDS) == sea(t) and kind[region[n]] != "summit")
            if votes:
                took[t] = sorted(votes.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
            else:
                left.append(t)
        if not took:
            break
        region.update(took)
        free = left
    while free:                                       # an island in a named sea, a lake in a named land: it lies in that name
        took, left = {}, []
        for t in free:
            votes = collections.Counter(region[n] for n in land.nb[t] if n in region and kind[region[n]] != "summit")
            if votes:
                took[t] = sorted(votes.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
            else:
                left.append(t)
        if not took:
            break                                     # a planet with no name at all
        region.update(took)
        free = left
    return region


# ---- the letters of a name -----------------------------------------------------------------------------------------------------

def read_letters(path=LETTERS):
    """{face: {letter: width in heights of a capital}} of the sheet that sheet.py wrote."""
    import xml.etree.ElementTree as ET
    return {f.get("name"): {chr(int(l.get("c")[2:], 16)): float(l.get("w")) for l in f.findall("l")} for f in ET.parse(path).getroot().findall("face")}


def marks_of(text, kind):
    """[(face, letter, size)] of a name as it is drawn: a sea in italic as written, all other names in capitals and small capitals."""
    if kind in SEA_KINDS:
        return [("italic", c, 1.0) for c in text]
    return [("roman", c.upper(), 1.0 if (c.isupper() or not c.isalpha()) else SMALL) for c in text]


def widths_of(text, kind, letters):
    out = []
    for face, c, size in marks_of(text, kind):
        if c not in letters[face]:
            raise ValueError("the sheet of letters has no '%s' in %s (the name %s): add it in sheet.py" % (c, face, text))
        out.append(letters[face][c] * size)
    return out


# ---- the line of the letters ---------------------------------------------------------------------------------------------------

def _frame(c):
    """East and north at a point of the sphere (unit vectors); at a pole east is +z."""
    e = (-c[2], 0.0, c[0])
    m = math.hypot(e[0], e[2])
    e = (e[0] / m, 0.0, e[2] / m) if m > 1e-9 else (0.0, 0.0, 1.0)
    n = (e[1] * c[2] - e[2] * c[1], e[2] * c[0] - e[0] * c[2], e[0] * c[1] - e[1] * c[0])
    return e, n


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _unit(v):
    m = math.sqrt(_dot(v, v))
    return (v[0] / m, v[1] / m, v[2] / m)


class Flat(object):
    """A part of the planet laid flat round its middle, the unit one tile width. East is +x and north is +y."""

    def __init__(self, land, tiles):
        self.land = land
        s = [sum(land.vec[t][i] for t in tiles) for i in range(3)]
        self.c = _unit(s)
        self.e, self.n = _frame(self.c)
        self.xy = {t: self.to(land.vec[t]) for t in tiles}

    def to(self, v):
        a = math.acos(max(-1.0, min(1.0, _dot(v, self.c))))
        x, y = _dot(v, self.e), _dot(v, self.n)
        m = math.hypot(x, y)
        k = a / self.land.tile_arc / m if m > 1e-12 else 0.0
        return (x * k, y * k)

    def back(self, x, y):
        r = math.hypot(x, y)
        if r < 1e-12:
            return self.c
        a = r * self.land.tile_arc
        d = (x / r, y / r)
        return _unit(tuple(math.cos(a) * self.c[i] + math.sin(a) * (d[0] * self.e[i] + d[1] * self.n[i]) for i in range(3)))


def depth_of(land, tiles):
    """{tile: rings between it and the edge of the set}: 1 at the edge."""
    tiles = set(tiles)
    d = {t: 1 for t in tiles if any(n not in tiles for n in land.nb[t]) or len(land.nb[t]) < 5}
    q = collections.deque(d)
    while q:
        a = q.popleft()
        for n in land.nb[a]:
            if n in tiles and n not in d:
                d[n] = d[a] + 1
                q.append(n)
    for t in tiles:
        d.setdefault(t, 1)
    return d


def arc_point(mid, ang, bend, s):
    """The point at the way s along a bow through `mid` in the direction `ang`; bend = 1/radius, + bows the ends up (to the left)."""
    if abs(bend) < 1e-9:
        return (mid[0] + s * math.cos(ang), mid[1] + s * math.sin(ang)), ang
    r = 1.0 / bend
    cx, cy = mid[0] - r * math.sin(ang), mid[1] + r * math.cos(ang)
    a = ang + s * bend
    return (cx + r * math.sin(a), cy - r * math.cos(a)), a


BENDS = (0.0, 1 / 60.0, -1 / 60.0, 1 / 30.0, -1 / 30.0, 1 / 18.0, -1 / 18.0, 1 / 11.0, -1 / 11.0, 1 / 7.0, -1 / 7.0)
ANGLES = tuple(math.radians(a) for a in range(-75, 91, 15))          # the letters never stand on their heads


def read_ground():
    """{name: brightness of the painted ground beside it, 0 to 1}, as ground.py read it in the game; {} with no reading."""
    if not os.path.exists(GROUND):
        return {}
    with open(GROUND, encoding="utf-8") as fh:
        return {r["name"]: float(r["brightness"]) for r in csv.DictReader(fh)}


def ink_of(name, kind, arc, ground):
    """light or dark. The ink follows the painting where the ground was read; a name with no reading goes by its kind and by how far
    it lies from the point under the sun."""
    if name in ground:
        return "light" if ground[name] < BRIGHT_FROM else "dark"
    return "light" if kind in DARK_KINDS or arc > NIGHT_FROM_OF.get(kind, NIGHT_FROM) else "dark"


def line_of(land, tiles, widths, tier, avoid=(), aim=AIM_CAPITALS, most=MOST_SPREAD, share=SHARE):
    """Where the letters of a name lie on its largest part: {points: [start, middle, end] unit vectors, height, spread, length, clear}.

    The line is a bow (or a straight line) that stays inside the part, as long and as far from its edge as the part allows; a level
    line wins over a tilted one of the same worth, and a line that covers fewer marked tiles wins.
    """
    part = parts_of(land, tiles)[0]
    flat, depth = Flat(land, part), depth_of(land, part)
    grid = collections.defaultdict(list)
    for t, (x, y) in flat.xy.items():
        grid[(int(math.floor(x)), int(math.floor(y)))].append(t)

    def tile_at(x, y):
        best, bd = None, 0.75 ** 2
        gx, gy = int(math.floor(x)), int(math.floor(y))
        for i in (gx - 1, gx, gx + 1):
            for j in (gy - 1, gy, gy + 1):
                for t in grid.get((i, j), ()):
                    q = flat.xy[t]
                    d = (q[0] - x) ** 2 + (q[1] - y) ** 2
                    if d < bd:
                        best, bd = t, d
        return best

    marked = {t for t in avoid if t in flat.xy}
    deepest = max(depth.values())
    seeds = sorted(part, key=lambda t: (-depth[t], t))
    seeds = [t for t in seeds if depth[t] >= max(1, deepest * 0.6)][:60] or seeds[:1]
    lo, hi = TIER_HEIGHT[tier]
    own, gaps = sum(widths), max(1, len(widths) - 1)                 # the letters side by side, in letter heights
    best = None
    for seed in seeds:
        mid = flat.xy[seed]
        for ang in ANGLES:
            for bend in BENDS:
                reach = []
                for sign in (1, -1):
                    s, clear = 0.0, []
                    while s < 45.0 and (abs(bend) < 1e-9 or s * abs(bend) < 1.25):
                        q, _ = arc_point(mid, ang, bend, sign * (s + 0.5))
                        t = tile_at(*q)
                        if t is None:
                            break
                        clear.append(depth[t])
                        s += 0.5
                    reach.append((s, clear))
                half = min(reach[0][0], reach[1][0])              # the name stands with its middle on the seed
                if half < 1.0:
                    continue
                length = 2 * half * share
                k = max(1, int(length / 2 / 0.5))
                room = min(reach[0][1][:k] + reach[1][1][:k] + [depth[seed]])      # rings to the edge at the tightest place under the name
                height = min(hi, max(lo, min(room * 1.1, length / (own + gaps * aim))))
                need = own * height
                if need > 2 * half * 0.96:
                    height = 2 * half * 0.96 / own
                    need = 2 * half * 0.96
                    if height < lo * 0.6:
                        continue
                spread = min(most, max(0.0, (length - need) / (gaps * height)))
                run = need + spread * gaps * height
                covered = 0
                if marked:
                    s = -run / 2
                    while s <= run / 2:
                        q, _ = arc_point(mid, ang, bend, s)
                        t = tile_at(*q)
                        covered += t in marked
                        s += 1.0
                worth = (min(run, 30.0) + 2.0 * min(room, 3 * height) + 6.0 * height
                         - 7.0 * abs(ang) * min(run, 20.0) / 10.0 - 40.0 * abs(bend) * min(run, 20.0) - 6.0 * covered)
                if best is None or worth > best[0]:
                    best = (worth, mid, ang, bend, run, height, spread, room, covered)
    if best is None:                                               # one tile: a short level name on it
        mid = flat.xy[seeds[0]]
        best = (0.0, mid, 0.0, 0.0, own * lo * 0.6, lo * 0.6, 0.0, 1, 0)
    _, mid, ang, bend, run, height, spread, room, covered = best
    pts = [flat.back(*arc_point(mid, ang, bend, s)[0]) for s in (-run / 2, 0.0, run / 2)]
    return {"points": pts, "height": round(height, 3), "spread": round(spread, 3), "length": round(run, 2), "room": room,
            "covered": covered, "part": len(part)}


def game(v):
    """A direction of worldgeom in the frame of the game. Measured on the dump of 2026-12-30: with this turn the middle of the label of
    71 of the 72 old regions falls on a tile of its own region; with each of four other turns, 10 or fewer."""
    return (v[2], v[1], -v[0])


def labels_of(land, rows, region, avoid=(), letters=None):
    letters = letters or read_letters()
    by = collections.defaultdict(list)
    for t, n in region.items():
        by[n].append(t)
    out, ground, at = [], read_ground(), finder(land)
    seals = [{o["tile"] for o in land.p.places}]             # the tiles that a seal of the map covers: its own, and the rings round it from afar
    for _ in range(2):
        seals.append(seals[-1] | {n for t in seals[-1] for n in land.nb.get(t, ())})
    for r in rows:
        tiles = by.get(r["name"])
        if not tiles or r["more"]:
            continue
        peak = {max(tiles, key=lambda t: (land.p.tiles[t].elev, -t))} if r["kind"] == "summit" else set()      # the name of a peak stands beside the peak
        line = line_of(land, tiles, widths_of(r["name"], r["kind"], letters), r["tier"], set(avoid) | peak | seals[2 if r["tier"] == 1 else 1], AIM_SPREAD.get(r["kind"], AIM_CAPITALS),
                       MOST_SPREAD_OF.get(r["kind"], MOST_SPREAD), SHARE_OF.get(r["kind"], SHARE))
        mid = line["points"][1]
        arc = math.degrees(math.acos(max(-1.0, min(1.0, mid[0]))))
        out.append({"name": r["name"], "kind": r["kind"], "tier": r["tier"], "why": r["why"], "source": r["source"], "tiles": len(tiles),
                    "points": [[round(c, 6) for c in v] for v in line["points"]],
                    "game": [[round(c, 6) for c in game(v)] for v in line["points"]], "ink": ink_of(r["name"], r["kind"], arc, ground),
                    "tile": min(tiles, key=lambda t: -_dot(land.vec[t], mid)),
                    "height": line["height"], "spread": line["spread"], "length": line["length"], "room": line["room"],
                    "covered": line["covered"], "part": line["part"], "beside": room_of(region, at, line["points"], land.tile_arc)})
    return out


def room_of(region, tile_at, points, tile_arc, most=6.0):
    """How many tile widths the whole line of a name may move to the feet and to the tops of its letters while nine tenths of it stays on
    its own land: [down, up], in halves. tile_at: the tile under a direction. Where a sign of a marked place stands on the line, the game takes one beside it."""
    import letters as L
    bow = L.Bow(*[_unit(p) for p in points])
    own = region.get(tile_at(bow.at(bow.length / 2)[0]))
    out = []
    for side in (-1, 1):
        far, w = 0.0, 0.5
        while w <= most:
            a, on = side * w * tile_arc, 0
            for k in range(20):
                q, _, up = bow.at(bow.length * (0.05 + 0.90 * k / 19.0))
                on += region.get(tile_at(_unit(tuple(c * math.cos(a) + u * math.sin(a) for c, u in zip(q, up))))) == own
            if on < 18:
                break
            far, w = w, w + 0.5
        out.append(far)
    return out


def finder(land):
    """A direction -> the tile under it."""
    import numpy as np
    ids, vec = land.ids, np.array([land.vec[t] for t in land.ids])
    return lambda q: ids[int(np.argmax(vec @ np.array(q)))]


def xml_of(labels):
    esc = lambda s: s.replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")
    out = ['<?xml version="1.0" encoding="utf-8"?>',
           "<!-- The names of lands and seas of the planet Ash'karr, written by design/specs/2026-12-31-world-region-names/build.py; do not edit by hand.",
           "     line: three places (x,y,z of the game, from the middle of the planet) that the letters run through, from the first letter to the last;",
           "     at its own height a name fills this line. height: a capital letter in tile widths. tier: 1 read from the whole globe, 2 from the",
           "     middle, 3 close. kind: sea is written in italic, all other kinds in capitals. ink: dark on ground in the light, light on ground in the dark.",
           "     room: so many tile widths the line may move to the feet and to the tops of its letters and stay on its land. -->",
           "<names>"]
    for l in labels:
        out.append('  <name text="%s" kind="%s" tier="%d" height="%s" ink="%s" room="%s %s" line="%s"/>' % (
            esc(l["name"]), l["kind"], l["tier"], l["height"], l["ink"], l["beside"][0], l["beside"][1], " ".join("%s,%s,%s" % tuple(q) for q in l["game"])))
    out.append("</names>")
    return "\n".join(out) + "\n"


def marked_tiles(p, folder):
    """The tiles that a name should leave free: towns, the marked places of the plan, and the lone islands."""
    out = {o["tile"] for o in p.places if o.get("isSettlement")}
    for name in ("called_out_tiles.csv", "islands.csv"):          # a name in a sea keeps off the lone islands: each is a place to land
        path = os.path.join(folder, name)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                out |= {int(r["tile"]) for r in csv.DictReader(fh)}
    return out


def mount_tiles(land):
    """The tiles under the great mount of the city that covers a land (<ruins> of looks.xml): it is the one mark of the middle, and no name hides it. The hub is found
    as the game finds it (RM_WheelHub): the deepest tile of the largest patch, the lowest number of equals."""
    import xml.etree.ElementTree as ET
    out = set()
    for biome in {c.get("biome") for c in ET.parse(os.path.join(os.path.dirname(os.path.dirname(LETTERS)), "WorldLooks", "looks.xml")).getroot().iter("ruins")}:
        tiles = {t for t in land.ids if land.p.tiles[t].biome == biome}
        if tiles:
            depth = depth_of(land, parts_of(land, tiles)[0])
            out |= land.rings(min(depth, key=lambda t: (-depth[t], t)), 2)
    return out


def build(planet_folder, out, p=None):
    import planet as P
    p = p or P.read_dump(planet_folder)
    land = Land(p)
    rows = read_rows(os.path.join(HERE, "regions.csv"))
    region = assign(land, rows)
    avoid = marked_tiles(p, os.path.join(os.path.dirname(HERE), "2026-12-30-marks-and-landforms")) | mount_tiles(land)
    labels = labels_of(land, rows, region, avoid)
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "region_tiles.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(("tile", "region"))
        for t in land.ids:
            w.writerow((t, region.get(t, "")))
    with open(os.path.join(out, "labels.json"), "w", encoding="utf-8") as fh:
        json.dump(labels, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    return land, rows, region, labels


def rooms(planet_folder, out):
    """The room of each name of labels.json, worked out again without the search for the lines (100 seconds)."""
    import planet as P
    land = Land(P.read_dump(planet_folder))
    with open(os.path.join(out, "region_tiles.csv"), encoding="utf-8") as fh:
        region = {int(r["tile"]): r["region"] for r in csv.DictReader(fh)}
    with open(os.path.join(out, "labels.json"), encoding="utf-8") as fh:
        labels = json.load(fh)
    at = finder(land)
    for l in labels:
        l["beside"] = room_of(region, at, l["points"], land.tile_arc)
    with open(os.path.join(out, "labels.json"), "w", encoding="utf-8") as fh:
        json.dump(labels, fh, indent=1, ensure_ascii=False)
        fh.write("\n")
    return labels


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--planet", default=PLANET)
    ap.add_argument("--out", default=HERE)
    ap.add_argument("--maps", help="a folder for pictures of the result")
    ap.add_argument("--mod", action="store_true", help="write names.xml into the mod too")
    ap.add_argument("--rooms", action="store_true", help="the lines stay: work out only how far each may move to its sides")
    a = ap.parse_args(argv)
    if a.rooms:
        labels = rooms(a.planet, a.out)
        with open(os.path.join(os.path.dirname(LETTERS) if a.mod else a.out, "names.xml"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(xml_of(labels))
        print("%d names; no room beside their line: %s" % (len(labels), ", ".join(l["name"] for l in labels if l["beside"] == [0.0, 0.0]) or "none"))
        return 0
    land, rows, region, labels = build(a.planet, a.out)
    named = collections.Counter(region.values())
    for r in rows:
        if r["name"] not in named and not r["more"]:
            print("NO TILE: %s (its rule takes nothing on this planet)" % r["name"])
    print("%d names on %d of %d tiles; %d tiles keep no name" % (len(labels), len(region), len(land.ids), len(land.ids) - len(region)))
    with open(os.path.join(os.path.dirname(LETTERS) if a.mod else a.out, "names.xml"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(xml_of(labels))
    if a.maps:
        import maps
        maps.draw(land, rows, region, labels, a.maps)
    return 0


if __name__ == "__main__":
    sys.exit(main())
