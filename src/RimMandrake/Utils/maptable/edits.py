"""edits.py - what each kind of edit does to the tiles: the planet and the words in, {tile: its new state} out.

Pure: no game, no files. cli.py writes the answer to the game and to the list. The kinds that roll the game's own dice (a new
mutator, a new landmark) and the ones that are not tile state (settlements, region names) are in cli.py.
"""
import zlib

import planet as P

LAPSE = 5.5 / 1000.0          # degrees lost for each metre of height (ASHKARR_WORLD_DEFINITION.md §3, the ruled heat)
MOST_DIST = 255               # the save keeps the distance number of a river tile in one byte
RIVERS = ("Creek", "River", "LargeRiver", "HugeRiver")
ROADS = ("DirtPath", "DirtRoad", "StoneRoad", "AncientAsphaltRoad", "AncientAsphaltHighway")


class Refused(ValueError):
    """The edit cannot be done as asked; the text says why and what to say instead."""


def _each(p, tiles, change):
    out = {}
    for t in tiles:
        s = p.tiles[t].copy()
        change(s)
        if s != p.tiles[t]:
            out[t] = s
    return out


def biome(p, tiles, name):
    return _each(p, tiles, lambda s: setattr(s, "biome", name))


def paint(p, plan):
    """{tile: biome}, as a repaint plan gives it."""
    gone = [t for t in plan if t not in p.tiles]
    if gone:
        raise Refused("tiles that are not on the planet: %s" % gone[:5])
    return _each(p, plan, lambda s: setattr(s, "biome", plan[s.id]))


def hills(p, tiles, level):
    if str(level).isdigit():
        n = int(level)
    else:
        hit = [i for i, h in enumerate(P.HILLS) if h.replace(" ", "").startswith(str(level).lower().replace(" ", ""))]
        n = hit[0] if hit else 0
    if not 1 <= n <= 5:
        raise Refused("hills are 1 flat, 2 small hills, 3 large hills, 4 mountains, 5 impassable")
    return _each(p, tiles, lambda s: setattr(s, "hills", n))


def height(p, tiles, metres):
    """Metres, or +metres / -metres from what each tile has. The heat follows the height by the ruled loss, so a raised tile is
    cooler at once."""
    more = str(metres)[0] in "+-"

    def change(s):
        new = s.elev + float(metres) if more else float(metres)
        if (new <= 0) != (s.elev <= 0):
            raise Refused("tile %d would go from %s to %s: at 0 m or less the game makes a tile water, so change the biome with it "
                          "(this command never turns land into sea or sea into land)" % ((s.id,) + (("sea", "land") if new > 0 else ("land", "sea"))))
        s.heat = round(s.heat - LAPSE * (max(0.0, new) - max(0.0, s.elev)), 1)
        s.elev = float(round(new))
    return _each(p, tiles, change)


def heat(p, tiles, degrees):
    return _each(p, tiles, lambda s: setattr(s, "heat", round(float(degrees), 1)))


def rain(p, tiles, mm):
    return _each(p, tiles, lambda s: setattr(s, "rain", float(round(float(mm)))))


def pollution(p, tiles, share):
    """0 is clean ground and 1 is wholly polluted."""
    if not 0 <= float(share) <= 1:
        raise Refused("pollution goes from 0 (clean) to 1 (all of the tile)")
    return _each(p, tiles, lambda s: setattr(s, "pollution", round(float(share), 3)))


def _wander(a, b):
    """A cost between 1 and 1.6 that is the same for the same step every time, so a path winds and a replay is equal."""
    return 1.0 + 0.6 * (zlib.crc32(b"%d-%d" % (min(a, b), max(a, b))) % 1000) / 1000.0


def path(p, tiles, sea_ends=False):
    """The steps of a line. Two tiles that do not touch are joined by a winding way over land: rough ground costs more, no sea."""
    out = [tiles[0]]
    for b in tiles[1:]:
        a = out[-1]
        if b in p.near(a):
            out.append(b)
            continue

        def step(x, y):
            if p.tiles[y].biome in P.SEAS and y != b:
                return None
            if p.tiles[y].hills >= 5 and y != b:
                return None
            return _wander(x, y) + 0.4 * max(0, p.tiles[y].hills - 1) + max(0.0, p.tiles[y].elev - p.tiles[x].elev) / 150.0
        way = p.route(a, b, step)
        if way is None:
            raise Refused("no way over land from tile %d to tile %d" % (a, b))
        out += way[1:]
    if len(set(out)) != len(out):
        raise Refused("the line crosses itself: give fewer points, or in the order of the flow")
    return out


def _line(p, tiles, kind, name, known):
    if name not in known:
        raise Refused("%s is one of %s" % (kind, ", ".join(known)))
    if len(tiles) < 2:
        raise Refused("a %s needs two tiles or more" % kind)
    way = path(p, tiles)
    new = {t: p.tiles[t].copy() for t in way}
    for a, b in zip(way, way[1:]):
        getattr(new[a], kind + "s")[b] = name
        getattr(new[b], kind + "s")[a] = name
    return way, new


def _changed(p, new):
    return {t: s for t, s in new.items() if s != p.tiles[t]}


def _marked(p, new):
    """Give each tile whose river changed the mark that its map needs, by the game's own rule: one link is a headwater, two are a
    river, three or more are a confluence. A mark that still fits stays (an island, a delta, a strange water). A biome that lets
    no river show gets no mark: the game would look for a river there, find none and fail."""
    after = {m for s in p.tiles.values() if s.rivers
             for i, k in enumerate(s.mutators) if k in P.RIVER_MARKS for m in s.mutators[i + 1:]} - set(P.RIVER_MARKS)
    for t, s in new.items():
        have = [m for m in s.mutators if m in P.RIVER_MARKS]
        n = len(s.rivers) if p.shows_river(t, s) else 0
        right = "Headwater" if n == 1 else "River" if n == 2 else "RiverConfluence"
        if n and any(m == right or m.startswith("VEE_") or m == "RiverDelta" or (m == "RiverIsland" and n > 1) for m in have):
            continue
        if not n and not have:
            continue
        s.mutators = [m for m in s.mutators if m not in have and not (n and m == "VEE_DryRiver")]
        if n:                                   # at the place in the list where the other river tiles have it
            at = next((i for i, m in enumerate(s.mutators) if m in after), len(s.mutators))
            s.mutators.insert(at, right)
    return new


def river_mend(p, tiles):
    """Give the tiles that show a river and have no mark of it their mark, and take the mark from tiles that show none."""
    bad = [t for t in tiles if p.shows_river(t) != bool(set(p.tiles[t].mutators) & set(P.RIVER_MARKS))]
    if not bad:
        raise Refused("each river there has its mark already")
    return _changed(p, _marked(p, {t: p.tiles[t].copy() for t in bad}))


def _check_river_steps(p, new):
    """Refuse an edit that leaves a link with one end, or that makes a step with no direction. A step may fall by more than one:
    where a river splits and joins again, its two ways differ in length. A flat step from before the edit stands (the checker
    names it), or nobody could cut or turn the river that has one."""
    for a, tile in new.items():
        for b, kind in tile.rivers.items():
            other = new.get(b, p.tiles[b])
            if other.rivers.get(a) != kind:
                raise Refused("the river link between tiles %d and %d needs both ends" % (a, b))
            was_flat = b in p.tiles[a].rivers and p.tiles[a].dist == p.tiles[b].dist
            if tile.dist == other.dist and not was_flat:
                raise Refused("there would be no direction between tiles %d and %d (both %d)" % (a, b, tile.dist))


def river_add(p, tiles, name="Creek"):
    """A river from its SOURCE (first tile) to its MOUTH (last tile). The distance number falls all the way to the mouth, and a
    river that joins another takes its numbers from the tile where it joins."""
    way, new = _line(p, tiles, "river", name, RIVERS)
    old = [i for i, t in enumerate(way) if p.tiles[t].rivers]
    if not old:
        for i, t in enumerate(way):
            new[t].dist = len(way) - 1 - i
    else:
        for i, t in enumerate(way):
            if i in old:
                continue
            below = [j for j in old if j > i]
            new[t].dist = p.tiles[way[below[0]]].dist + below[0] - i if below else p.tiles[way[old[-1]]].dist - (i - old[-1])
        low = min(new[t].dist for t in way)
        if low < 0:                       # a branch longer than what is left below the join: lift the whole river
            whole = set().union(*(p.river(way[j]) for j in old))
            for t in whole | set(way):
                new.setdefault(t, p.tiles[t].copy()).dist -= low
    for a, b in zip(way, way[1:]):
        if new[a].dist <= new[b].dist:
            raise Refused("the river that is there already flows the other way between tiles %d and %d (%d, then %d): turn it round "
                          "first, or lay the new one toward its source" % (a, b, new[a].dist, new[b].dist))
    if max(s.dist for s in new.values()) > MOST_DIST:
        raise Refused("the river would be longer than %d steps, and the save cannot hold that" % MOST_DIST)
    _check_river_steps(p, new)
    return _changed(p, _marked(p, new))


def _cut(p, tiles, kind, whole_line):
    """Take links away. Two tiles or more: the links between them. One tile: every link on it."""
    attr, ts, new = kind + "s", set(tiles), {}
    if whole_line:
        if kind == "river":
            ts = set().union(*(p.river(t) for t in tiles))
        else:
            raise Refused("a road net is all one piece: name the tiles of the part to take away")
    for t in ts:
        for n in getattr(p.tiles[t], attr):
            if n in ts or len(tiles) == 1:
                for a, b in ((t, n), (n, t)):
                    getattr(new.setdefault(a, p.tiles[a].copy()), attr).pop(b, None)
    if not new:
        raise Refused("no %s there" % kind)
    return new


def river_remove(p, tiles, whole=False):
    new = _cut(p, tiles, "river", whole)
    for s in new.values():
        if not s.rivers:
            s.dist = 0
    _check_river_steps(p, new)
    return _changed(p, _marked(p, new))


def river_turn(p, tile, mouth=None):
    """Turn the whole river of this tile round: its old source becomes the mouth, or the tile given as mouth does."""
    r = p.river(tile)
    if len(r) < 2:
        raise Refused("no river on tile %d" % tile)
    if mouth is None:
        top = max(p.tiles[t].dist for t in r)
        mouth = min(t for t in r if p.tiles[t].dist == top)
    if mouth not in r:
        raise Refused("tile %d is not on the river of tile %d" % (mouth, tile))
    hops, edge = {mouth: 0}, [mouth]
    while edge:
        nxt = []
        for t in edge:
            for n in p.tiles[t].rivers:
                if n not in hops:
                    hops[n] = hops[t] + 1
                    nxt.append(n)
        edge = nxt
    new, dist = {t: p.tiles[t].copy() for t in r}, {}
    for t in sorted(hops, key=lambda t: (hops[t], t)):           # where a river splits and joins again, two ways may be equally long:
        dist[t] = 1 + max((dist[n] for n in p.tiles[t].rivers if n in dist), default=-1)      # one step more than each tile below
        new[t].dist = dist[t]
    if max(dist.values()) > MOST_DIST:
        raise Refused("the river would be longer than %d steps, and the save cannot hold that" % MOST_DIST)
    _check_river_steps(p, new)
    return _changed(p, new)


def road_add(p, tiles, name="DirtRoad"):
    return _changed(p, _line(p, tiles, "road", name, ROADS)[1])


def road_remove(p, tiles):
    return _changed(p, _cut(p, tiles, "road", False))


def mutator_remove(p, tiles, name):
    def change(s):
        s.mutators = [m for m in s.mutators if m.lower() != name.lower()]
    out = _each(p, tiles, change)
    if not out:
        raise Refused("none of these tiles has the mutator %s" % name)
    return out


def landmark_remove(p, tiles, rolled=None):
    """Take the landmark away, and with it the mutators its own def can put on a tile (`rolled` = {landmark def: names})."""
    def change(s):
        if s.landmark:
            mine = set((rolled or {}).get(s.landmark[0], ()))
            s.mutators = [m for m in s.mutators if m not in mine]
            s.landmark = None
    out = _each(p, tiles, change)
    if not out:
        raise Refused("no landmark there")
    return out


def landmark_name(p, tile, name):
    s = p.tiles[tile]
    if not s.landmark:
        raise Refused("no landmark on tile %d" % tile)
    return _each(p, [tile], lambda s: setattr(s, "landmark", (s.landmark[0], name, s.landmark[2])))


def region_assign(p, tiles, region):
    return _each(p, tiles, lambda s: setattr(s, "region", region))
