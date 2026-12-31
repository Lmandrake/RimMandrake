"""maptable - edit the planet of the running game, tile by tile, while the user looks at it and speaks.

The user clicks a tile on the globe; `here` is that tile. Every edit shows at once, goes on the list in git with the user's
words (--said), and can be taken back. HOW_TO_RUN_A_SITTING.md in design/specs/2026-12-28-map-table/ is the one page to read.

  maptable start <sitting> [--from SAVE]     copy the save, load the copy, begin the list
  maptable resume <sitting>                  the game was closed: a fresh copy, the whole list done again, go on
  maptable here [tile]                       everything about the tile that is selected
  maptable biome <tiles> <biome>             e.g. biome here+1 Abyss
  maptable hills <tiles> <1-5 or word>       flat, small, large, mountains, impassable
  maptable height <tiles> <m, +m or -m>      the heat follows the height
  maptable heat <tiles> <C>        maptable rain <tiles> <mm>        maptable pollution <tiles> <0-1>
  maptable river add <source,...,mouth> [Creek|River|LargeRiver|HugeRiver]
  maptable river remove <tiles>    maptable river remove-all <tile>    maptable river turn <tile> [new mouth]
  maptable river mend <tiles>                put the river of the globe on the map of the tile too
  maptable road add <tiles> [DirtPath|DirtRoad|StoneRoad]              maptable road remove <tiles>
  maptable mutator add|remove <tiles> <def>
  maptable landmark set <tile> <def> [name]  maptable landmark name <tile> <name>   maptable landmark remove <tiles>
  maptable place add <tile> <faction> <name> | move <tile> <to> | name <tile> <name> | faction <tile> <faction> | remove <tile>
  maptable region name <tile> <name> | join <tiles> <region> | new <tiles> <name> | label <tile> <to tile> | size <tile> <tiles wide>
  maptable paint <plan.csv>                  a whole repaint plan (columns tile, biome) as one edit
  maptable undo [n or stop]    maptable list        maptable check [ruling ...]
  maptable tour         maptable go <stop or tile> [place of the stop]      maptable take <stop>     (take = do my pick of that stop)
  maptable shot <name>                       a picture of the globe as it is on the screen
  maptable adopt                             put changes on the list that something else made in the game
  maptable replay <list.jsonl> [--save-as N] do a whole list again on the planet that is loaded
  maptable land                              commit the list and push it

<tiles>: here, here+2 (two rings round it), 11943, 11943+1, 3-9, region:Dune Sea, biome:RM_Wastes, mutator:X, landmark:X,
arc>90, elev<200, heat<-5, rain>0, pollution>0, all. A comma joins, & keeps what is in both, ! turns a set round: "biome:RM_Wastes&arc>90&!region:Salt".
"""
import argparse
import datetime
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import edits as E                                                                                                  # noqa: E402
import game as G                                                                                                   # noqa: E402
import planet as P                                                                                                 # noqa: E402
import promises as Q                                                                                               # noqa: E402
import record as R                                                                                                 # noqa: E402

REPO = os.path.abspath(os.path.join(P.UTILS, "..", "..", ".."))
LISTS = os.path.join(REPO, "world", "map_table")
TOUR = os.path.join(REPO, "design", "specs", "2026-12-28-map-table", "tour.json")
WORLD_SAVE = "ASHKARR_NAMES_SMALL_2026-12-31"
NEAR, GLOBE = 200, 1100
SHOWN = 12                                       # faults and tiles printed before "and N more"
LAND_S = 3600                                    # danger: a push that hangs holds the sitting. A landing of a data file takes under 5 min


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def session_file():
    return os.path.join(G.store("rimmandrake", "map_table"), "session.json")


def session(**change):
    """What sitting is open: {sitting, list, save, game}."""
    f = session_file()
    s = {}
    if os.path.exists(f):
        with open(f, encoding="utf-8") as fh:
            s = json.load(fh)
    if change:
        s.update(change)
        with open(f + ".new", "w", encoding="utf-8") as fh:
            json.dump(s, fh, indent=1)
        os.replace(f + ".new", f)
    return s


def the_list(s=None):
    s = s or session()
    if not s.get("list"):
        raise E.Refused("no sitting is open: maptable start <name>")
    return R.Record(os.path.join(LISTS, os.path.basename(s["list"])))


def full_name(word, known):
    """`Abyss` or `the rot` to the def that the planet or the game knows; a word that fits none comes back as typed."""
    bare = lambda s: s.lower().replace(" ", "").replace("_", "").replace("'", "")
    for k in known:
        if k.lower() == word.lower():
            return k
    strip = lambda k: bare(k.split("_", 1)[1] if k.split("_", 1)[0] in ("RM", "RUT", "RSW", "VEE") and "_" in k else k)
    hit = sorted({k for k in known if strip(k) in (bare(word), "the" + bare(word)) or bare(word) == "the" + strip(k)})
    if len(hit) > 1:
        raise E.Refused("'%s' may be %s" % (word, " or ".join(hit)))
    return hit[0] if hit else word


# ---- saying what a tile is -------------------------------------------------------------------------------------------
def compass(p, a, b):
    """Where b lies as seen from a: N, NE, E ... on the globe with north up."""
    la, lb = float(p.geom.lat[a]), float(p.geom.lat[b])
    dl = math.radians(float(p.geom.lon[b]) - float(p.geom.lon[a]))
    ra, rb = math.radians(la), math.radians(lb)
    y, x = math.sin(dl) * math.cos(rb), math.cos(ra) * math.sin(rb) - math.sin(ra) * math.cos(rb) * math.cos(dl)
    return ("N", "NE", "E", "SE", "S", "SW", "W", "NW")[int((math.degrees(math.atan2(y, x)) + 360 + 22.5) // 45) % 8]


def describe(p, t, faults=None):
    s = p.tiles[t]
    out = ["Tile %d: %s, %s" % (t, s.biome, "in %s" % p.region_name(t) if p.region_name(t) else "in no named region"),
           "  %.1f degrees from the point under the sun, %d m high, %s, %.0f C%s" % (
               p.arc(t), s.elev, P.HILLS[s.hills], s.heat, ", %d mm of rain" % s.rain if s.rain else "")]
    if s.rivers:
        up, down = p.downstream(t)
        say = lambda ns: ", ".join("%d %s (%s, %s)" % (n, compass(p, t, n), s.rivers[n], p.tiles[n].biome) for n in ns)
        flat = [n for n in s.rivers if n not in up + down]
        out.append("  river: water comes from %s; it goes to %s%s. Steps left to the mouth: %d" % (
            say(up) or "nowhere, this is the source", say(down) or "nowhere, this is the mouth",
            "; NO DIRECTION to %s" % say(flat) if flat else "", s.dist))
    if s.roads:
        out.append("  road: " + ", ".join("to %d %s (%s)" % (n, compass(p, t, n), d) for n, d in s.roads.items()))
    if s.landmark:
        out.append("  landmark: %s '%s'" % s.landmark[:2])
    for o in p.places_at(t):
        out.append("  %s: %s of %s" % (o.get("def", "place").lower(), o.get("name") or o.get("label"), o.get("factionName") or o.get("faction")))
    out.append("  mutators: " + (", ".join(s.mutators) or "none"))
    out.append("  around it: " + ", ".join("%s %d %s %d m" % (compass(p, t, n), n, p.tiles[n].biome, p.tiles[n].elev) for n in p.near(t)))
    if faults is not None:
        bad = ["%s (%s)" % (k, w) for k, v in faults.items() for x, w in v if x == t]
        out.append("  breaks: " + ("; ".join(bad) or "no ruling"))
    return "\n".join(out)


def show_changes(tiles):
    rows = []
    for t, (b, a) in sorted(tiles.items()):
        for f, x, y in b.changes(a):
            if f in ("rivers", "roads"):
                x, y = (", ".join("%d %s" % i for i in d.items()) or "none" for d in (x, y))
            elif f == "mutators":
                x, y = ", ".join(m for m in x if m not in y) or "-", ", ".join(m for m in y if m not in x) or "-"
            rows.append("  %d %s: %s -> %s" % (t, f, x, y))
    return rows[:SHOWN] + (["  ... and %d more changes" % (len(rows) - SHOWN)] if len(rows) > SHOWN else [])


def show_faults(title, rows):
    if rows:
        print("%s (%d):" % (title, len(rows)))
        for k, t, w in rows[:SHOWN]:
            print("  tile %d: %s [%s]" % (t, w, k))
        if len(rows) > SHOWN:
            print("  ... and %d more" % (len(rows) - SHOWN))


# ---- doing one edit --------------------------------------------------------------------------------------------------
VERBS = {"river": ("add", "remove", "remove-all", "mend", "turn"), "road": ("add", "remove"), "mutator": ("add", "remove"),
         "landmark": ("set", "remove", "name"), "place": ("add", "remove", "move", "name", "faction"),
         "region": ("name", "join", "new", "label", "size")}                 # the actions of each kind of edit that has them


def plan(g, p, words, here):
    """The words of an edit to (tiles {id: Tile after}, places [(before, after)], regions [(before, after)]). For the two kinds
    that roll the game's dice the game does the edit here and the states after are read back."""
    a = list(words)
    kind = a.pop(0)
    sel = lambda w: p.select(w, here)
    one = lambda w: sel(w)[0]

    def need(n, how):
        if len(a) < n:
            raise E.Refused("say: maptable %s" % how)
    if kind == "paint":
        need(1, "paint <plan.csv>")
        return E.paint(p, P.tiles_of_csv(a[0])), [], []
    if kind in ("biome", "hills", "height", "heat", "rain", "pollution"):
        need(2, "%s <tiles> <value>" % kind)
        v = " ".join(a[1:])
        if kind == "biome":
            v = full_name(v, {s.biome for s in p.tiles.values()})
        return getattr(E, kind)(p, sel(a[0]), v), [], []
    need(2, "%s <verb> <tiles> ..." % kind)
    verb, where, rest = a[0], a[1], a[2:]
    if kind in VERBS and verb not in VERBS[kind]:
        raise E.Refused("no edit is called '%s %s': %s takes %s" % (kind, verb, kind, ", ".join(VERBS[kind])))
    if kind == "river":
        if verb == "add":
            return E.river_add(p, sel(where), full_name(rest[0], E.RIVERS) if rest else "Creek"), [], []
        if verb in ("remove", "remove-all"):
            return E.river_remove(p, sel(where), whole=verb == "remove-all"), [], []
        if verb == "mend":
            return E.river_mend(p, sel(where)), [], []
        if verb == "turn":
            return E.river_turn(p, one(where), one(rest[0]) if rest else None), [], []
    if kind == "road" and verb in ("add", "remove"):
        return (E.road_add(p, sel(where), full_name(rest[0], E.ROADS) if rest else "DirtRoad") if verb == "add"
                else E.road_remove(p, sel(where))), [], []
    if kind == "mutator":
        need(3, "mutator add|remove <tiles> <mutator>")
        name = full_name(rest[0], {m for s in p.tiles.values() for m in s.mutators})
        if verb == "remove":
            return E.mutator_remove(p, sel(where), name), [], []
        if verb == "add":
            ts = sel(where)
            g.call("jawa/world_mutators_set", action="add", mutators=name, tiles=",".join(map(str, ts)))
            return g.tiles(ts), [], []
    if kind == "landmark":
        rows = {d["def"]: d["mutators"] for d in g.call("jawa/world_landmarks_get", defs=True)["landmarkDefs"]} if verb != "name" else {}
        if verb == "remove":
            return E.landmark_remove(p, sel(where), rows), [], []
        need(3, "landmark %s <tile> <%s>" % (verb, "name" if verb == "name" else "def> [name"))
        if verb == "name":
            return E.landmark_name(p, one(where), " ".join(rest)), [], []
        if verb == "set":
            t, d = one(where), full_name(rest[0], rows)
            if d not in rows:
                raise E.Refused("the game knows no landmark '%s'" % rest[0])
            if p.tiles[t].landmark:                 # the old one goes first, with the mutators that it brought
                g.put(list(E.landmark_remove(p, [t], rows).values()))
            g.call("jawa/world_landmarks_set", action="add", **{"def": d, "tiles": str(t), "forced": True})
            after = g.tiles([t])
            if rest[1:]:
                after = {t: E.landmark_name(p.with_tiles(after), t, " ".join(rest[1:]))[t]}
                g.put(list(after.values()))
            return after, [], []
    if kind == "place":
        return {}, [place_change(p, verb, one(where), rest, one)], []
    if kind == "region":
        return region_change(p, verb, where, rest, sel)
    raise E.Refused("no edit is called '%s %s' (maptable --help lists them)" % (kind, verb))


def place_change(p, verb, t, rest, one):
    at = [R.place_row(o) for o in p.places_at(t) if o.get("isSettlement")]
    if verb == "add":
        if at:
            raise E.Refused("%s is on tile %d already" % (at[0]["name"], t))
        if len(rest) < 2:
            raise E.Refused("say: maptable place add <tile> <faction def> <name>")
        fac = full_name(rest[0], {o["faction"] for o in p.places if o.get("faction")})
        return None, {"def": "Settlement", "tile": t, "faction": fac, "name": " ".join(rest[1:])}
    if not at:
        raise E.Refused("no settlement on tile %d" % t)
    if verb == "remove":
        return at[0], None
    if not rest or verb not in ("move", "name", "faction"):
        raise E.Refused("say: maptable place move|name|faction <tile> <value>")
    v = {"move": lambda: one(rest[0]), "name": lambda: " ".join(rest),
         "faction": lambda: full_name(rest[0], {o["faction"] for o in p.places if o.get("faction")})}[verb]()
    if verb == "move" and any(o.get("isSettlement") for o in p.places_at(v)):
        raise E.Refused("tile %d has a settlement already" % v)
    return at[0], dict(at[0], **{{"move": "tile"}.get(verb, verb): v})


def region_change(p, verb, where, rest, sel):
    ts = sel(where)
    val = " ".join(rest)
    by_name = {r["name"].lower(): r for r in p.regions.values()}
    if not val:
        raise E.Refused("say: maptable region %s <tiles> <value>" % verb)
    if verb == "join":
        if val.lower() not in by_name:
            raise E.Refused("no region is called '%s'" % val)
        return E.region_assign(p, ts, by_name[val.lower()]["uniqueID"]), [], []
    if verb == "new":
        if val.lower() in by_name:
            raise E.Refused("a region is called '%s' already: use region join" % val)
        mid = min(ts, key=lambda t: sum(p.geom.arc_deg(t, x) for x in ts[:200]))
        c = [float(x) for x in p.geom.vec[mid]]
        return E.region_assign(p, ts, NEW_REGION), [], [(None, {"uniqueID": NEW_REGION, "def": "Desert", "name": val, "drawAngle": 0.0,
                                                               "maxDrawSizeInTiles": max(4.0, round(math.sqrt(len(ts)), 1)), "center_tile": mid,
                                                               "drawCenter": dict(zip("xyz", c))})]
    old = p.regions.get(p.tiles[ts[0]].region)
    if old is None:
        raise E.Refused("tile %d is in no region" % ts[0])
    old = R.region_row(old)
    if verb == "name":
        return {}, [], [(old, dict(old, name=val))]
    if verb == "size":
        return {}, [], [(old, dict(old, maxDrawSizeInTiles=float(val)))]
    return {}, [], [(old, dict(old, center_tile=sel(val)[0]))]                # label


NEW_REGION = -7            # stands in a plan for the id that the game gives a region at the moment it is made


def write_places(g, pairs):
    done = []
    for before, after in pairs:
        i = None
        if before:
            hit = [o for o in g.places() if R.place_row(o) == before]
            if not hit:
                raise G.GameSays("no settlement %s on tile %s" % (before["name"], before["tile"]))
            i = str(hit[0]["id"])
        if after is None:
            g.call("jawa/world_objects_remove", ids=i)
        elif before is None:
            g.call("jawa/world_objects_add", **after)
        else:
            g.call("jawa/world_objects_set", ids=i, **{k: after[k] for k in ("tile", "faction", "name") if after[k] != before[k]})
        if after and not any(R.place_row(o) == after for o in g.places()):
            raise G.GameSays("the game does not show %s as written" % after)
        done.append((before, after))
    return done


def write_regions(g, pairs, ids):
    """Writes the labels; -> the pairs as they are now. `ids` {region id in the pairs: id in this game} grows with each one."""
    done = []
    for before, after in pairs:
        if after is None:
            i = ids.get(before["uniqueID"], before["uniqueID"])
            g.call("jawa/world_features_set", action="delete", featureId=i)
            done.append((before, None))
            continue
        want = {"name": after["name"], "drawAngle": after["drawAngle"], "maxDrawSizeInTiles": after["maxDrawSizeInTiles"]}
        if after.get("center_tile") is not None:
            want["centerOnTile"] = after["center_tile"]
        else:
            want["drawCenter"] = ",".join(repr(after["drawCenter"][k]) for k in "xyz")
        if before is None:
            i = g.call("jawa/world_features_set", action="create", **{"def": after["def"]}, **want)["featureId"]
        else:
            i = ids.get(before["uniqueID"], before["uniqueID"])
            g.call("jawa/world_features_set", action="update", featureId=i, **want)
        ids[after["uniqueID"]] = i
        live = [R.region_row(r) for r in g.regions() if r["uniqueID"] == i][0]
        done.append((before, live))
    return done


def in_this_game(tile, ids):
    if tile.region in ids and ids[tile.region] != tile.region:
        tile = tile.copy()
        tile.region = ids[tile.region]
    return tile


def write(g, p, tiles, places, regions):
    """All three kinds to the game, shown on the globe.
    -> (tiles {id: (before, after)}, places, regions, {region id in the plan: id in this game}) as they are."""
    gone = [r for r in regions if r[1] is None]
    ids = {}
    regions = write_regions(g, [r for r in regions if r[1] is not None], ids)
    tiles = {t: in_this_game(s, ids) for t, s in tiles.items()}
    changed = {t: (p.tiles[t], s) for t, s in tiles.items() if s != p.tiles[t]}
    g.put([s for _, s in changed.values()])
    if gone:                                        # a region goes after its tiles have left it
        regions += write_regions(g, gone, ids)
    places = write_places(g, places)
    if not (changed or places or regions):
        raise E.Refused("nothing would change: it is so already")
    g.show_edit()
    return changed, places, regions, ids


def after_of(p, g, tiles, places, regions):
    q = p.with_tiles({t: a for t, (_, a) in tiles.items()})
    if places:
        q.places = g.places()
    if regions:
        q.regions = {r["uniqueID"]: r for r in g.regions()}
    new = {a.biome for _, a in tiles.values()} - {s.biome for s in p.tiles.values()}
    if new:
        q.dry = q.dry | set(g.dry_biomes(new))
    return q


def strangers(p, last):
    """What the game holds that the last look of this tool did not: {tile: (then, now)}."""
    return {t: (last.tiles[t], s) for t, s in p.tiles.items() if t in last.tiles and last.tiles[t] != s}


def known_planet(g):
    d = os.path.join(g.folder, "last")
    return P.read_dump(d) if os.path.exists(os.path.join(d, "states.txt")) else None


def keep_planet(g, p):
    d = os.path.join(g.folder, "last")
    os.makedirs(d, exist_ok=True)
    for name, text in (("states.txt", "\n".join(p.tiles[t].line() for t in sorted(p.tiles))), ("places.json", json.dumps(p.places)),
                       ("regions.json", json.dumps(list(p.regions.values()))), ("dry.json", json.dumps(sorted(p.dry)))):
        with open(os.path.join(d, name + ".new"), "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(os.path.join(d, name + ".new"), os.path.join(d, name))


def regions_to_undo(p, rec, undo, pairs):
    out = []
    for left, was in pairs:
        i = (left or was)["uniqueID"]
        live = R.region_row(p.regions[i]) if i in p.regions else None
        fields = [k for k in R.REGION if (left or {}).get(k) != (was or {}).get(k)]
        if left is None or was is None or live is None:
            conflict = fields if live != left else []
        else:
            conflict = [k for k in fields if live[k] != left[k]]
        if conflict:
            later = [e["n"] for e in rec.edits[undo:] if any(
                (a or b)["uniqueID"] == i and any((a or {}).get(k) != (b or {}).get(k) for k in conflict)
                for b, a in e["regions"])]
            raise E.Refused("edit %d cannot go back first: region %d changed again%s" % (
                undo, i, " in edit %d; undo that one first" % later[-1] if later else ""))
        restored = dict(live, **{k: was[k] for k in fields}) if live is not None and was is not None else was
        out.append((live, restored))
    return out


def do_edit(g, words, said, undo=None, stop=None, quiet=False):
    """One edit from the words to the globe and the list. -> the list's new row."""
    rec = the_list()
    p = g.dump("now")
    last = known_planet(g)
    odd = strangers(p, last) if last else {}
    if odd:
        raise E.Refused("something else changed %d tiles in the game since the last edit (tile %d first). `maptable adopt` puts them on "
                        "the list; then do this edit again" % (len(odd), min(odd)))
    if undo:
        t, places, regions = rec.back(undo)
        regions = regions_to_undo(p, rec, undo, regions)
        tiles, changed_again = R.put_back(p, t)
        if changed_again:
            k, field = changed_again[0]
            later = [e["n"] for e in rec.edits[undo:] if str(k) in e["tiles"] and
                     any(f == field for f, _, _ in P.Tile.parse(e["tiles"][str(k)][0]).changes(P.Tile.parse(e["tiles"][str(k)][1])))]
            raise E.Refused("edit %d cannot go back first: the %s of tile %d changed again%s" % (
                undo, field, k, " in edit %d; undo that one first" % later[-1] if later else ""))
    else:
        tiles, places, regions = plan(g, p, words, g.selected())
    changed, places, regions, _ = write(g, p, tiles, places, regions)
    does = "undo %d" % undo if undo else " ".join(words)
    row = rec.add(does, said, now(), changed, places, regions, undoes=undo, stop=stop)
    q = after_of(p, g, changed, places, regions)
    keep_planet(g, q)
    if not quiet:
        print("edit %d: %s (%d tiles%s)" % (row["n"], does, len(changed), "; %d settlement" % len(places) if places else ""))
        print("\n".join(show_changes(changed)))
        for b, a in places + regions:
            print("  %s -> %s" % ((b or {}).get("name", "none") if b else "none", "%s, tile %s" % (a["name"], a.get("tile", "-")) if a else "gone"))
        made, mended = Q.difference(Q.check(p), Q.check(q))
        show_faults("THIS EDIT BREAKS A RULING", made)
        show_faults("mended", mended)
        if not said and not undo:
            print("no words kept with it: add --said \"<the user's words>\" next time")
    return row


# ---- the commands ----------------------------------------------------------------------------------------------------
def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def dead_areas(g, save):
    """The kinds of area in the save that no mod of the running game has. One such area and the game throws away every
    area of its map, never finishes that map, and a save made then keeps the loss (ASHKARR_RULES_1_2026-12-29)."""
    with open(save, encoding="utf-8") as fh:
        blocks = re.findall(r"<areaManager>.*?</areaManager>", fh.read(), re.S)
    kinds = sorted({k for b in blocks for k in re.findall(r'<li Class="([^"]+)"', b)})
    return [k for k in kinds if not g.has_type(k)]


def load_copy(g, base, name):
    """Copy the save `base` to the new save `name` and load the copy; the base is never written. An area of a mod that is
    not in the running game is left out of the copy."""
    import game_paths
    import save_class_census
    src, dst = (os.path.join(game_paths.SAVES, n + ".rws") for n in (base, name))
    if not os.path.exists(src):
        raise E.Refused("no save %s in %s" % (base, game_paths.SAVES))
    if os.path.exists(dst):
        raise E.Refused("a save named %s is there already and is never written over: take another name" % name)
    g.to_menu()
    dead = dead_areas(g, src)
    if dead:
        save_class_census.strip_fatal(Path(src), Path(dst), dead)
        print("left out of the copy, because no mod of this game has them: the areas " + ", ".join(dead))
    else:
        shutil.copyfile(src, dst)
    g.call("rimworld/load_game_ready", saveName=name, ignoreModCompatibility=True)
    g.look(altitude=GLOBE)
    return src


def cmd_start(a):
    path = os.path.join(LISTS, a.words[0] + ".jsonl")
    if os.path.exists(path):
        raise E.Refused("the sitting %s has a list already (%s): take another name" % (a.words[0], path))
    with G.Game() as g:
        src = load_copy(g, a.save, a.words[0])
        p = g.dump("now")
        keep_planet(g, p)
    rec = R.Record(path)
    rec.begin(sitting=a.words[0], base=a.save, base_sha256=sha(src), tiles=len(p.tiles), at=now())
    session(sitting=a.words[0], list=os.path.basename(path), save=a.words[0], game=a.game)
    print("the copy '%s' of %s is loaded; the list is %s" % (a.words[0], a.save, path))
    summary(Q.check(p))


def summary(faults):
    if not faults:
        print("no ruling is broken")
    for r in Q.RULINGS:
        if r["name"] in faults:
            v = faults[r["name"]]
            print("%6d  %s\n        %s\n        first: tile %d, %s" % (len(v), r["name"], r["says"], v[0][0], v[0][1]))


def cmd_here(a):
    with G.Game() as g:
        p = g.dump("now")
        t = p.select(a.words[0])[0] if a.words else g.selected()
    if t is None:
        print("nothing is selected on the planet: ask for a click on a tile")
        return 1
    print(describe(p, t, Q.check(p)))


def cmd_check(a):
    with G.Game() as g:
        p = g.dump("now")
    bad = set(a.words) - {r["name"] for r in Q.RULINGS}
    if bad:
        raise E.Refused("no ruling is called %s; they are: %s" % (", ".join(sorted(bad)), ", ".join(r["name"] for r in Q.RULINGS)))
    faults = Q.check(p, a.words or None)
    summary(faults)
    if a.words:
        for t, w in faults.get(a.words[0], []):
            print("  tile %d: %s" % (t, w))
    return 1 if faults else 0


def cmd_undo(a):
    rec = the_list()
    w = a.words[0] if a.words else str(rec.last_live() or 0)
    if w.isdigit():
        ns = [int(w)]
        if not 0 < ns[0] <= len(rec.edits):
            raise E.Refused("nothing to undo")
        if ns[0] in rec.undone():
            raise E.Refused("edit %d is taken back already" % ns[0])
    else:
        ns = rec.live_of(find_stop(w)["id"])
        if not ns:
            raise E.Refused("no edit of the stop %s stands on the list" % find_stop(w)["id"])
    with G.Game() as g:
        for n in ns:
            do_edit(g, [], a.said, undo=n)


def cmd_list(a):
    rec = the_list()
    gone = rec.undone()
    print("%s: %d edits on a copy of %s" % (rec.head["sitting"], len(rec.edits), rec.head["base"]))
    for e in rec.edits:
        print("%4d%s %s  (%d tiles)%s" % (e["n"], " UNDONE" if e["n"] in gone else "", e["does"], len(e["tiles"]),
                                          "  \"%s\"" % e["said"] if e["said"] else ""))


def cmd_adopt(a):
    with G.Game() as g:
        p, last = g.dump("now"), known_planet(g)
        odd = strangers(p, last) if last else {}
        if not odd:
            print("the game holds nothing that the list does not")
            return
        row = the_list().add("adopt: changed outside this tool", a.said, now(), odd)
        keep_planet(g, p)
    print("edit %d: %d tiles that something else changed are on the list now" % (row["n"], len(odd)))


def again(g, rec):
    """The whole list as one change onto the planet that is loaded, checked before and read back after.
    -> (the planet now, {region id in the list: id in this game})."""
    tiles, places, regions = rec.fold()
    p = g.dump("now")
    if len(p.tiles) != rec.head["tiles"]:
        raise E.Refused("this planet has %d tiles and the list is for %d" % (len(p.tiles), rec.head["tiles"]))
    wrong = R.wrong_ground(p, tiles)
    if wrong:
        t, d = wrong[0]
        raise E.Refused("nothing written: %d tiles are not as the list found them (tile %d: %s). Load a fresh copy of %s" % (
            len(wrong), t, "; ".join("%s is %s, not %s" % (f, y, x) for f, x, y in d), rec.head["base"]))
    if not (tiles or places or regions):
        print("the list changes nothing")
        return p, {}
    ids = write(g, p, {t: s for t, (_, s) in tiles.items()}, places, regions)[3]
    q = g.dump("replayed")
    want = p.with_tiles({t: in_this_game(s, ids) for t, (_, s) in tiles.items()})
    off = [t for t in q.tiles if q.tiles[t] != want.tiles[t]]
    if off:
        raise G.GameSays("after the replay %d tiles are not as the list says (tile %d first)" % (len(off), off[0]))
    print("%d edits done again as one: %d tiles, %d settlements, %d regions; all %d tiles of the planet read back right" % (
        len(rec.edits), len(tiles), len(places), len(regions), len(q.tiles)))
    return q, ids


def cmd_resume(a):
    """Go on with a sitting whose game was closed: a fresh copy of its base save, the list done again, and the list stays open."""
    rec = R.Record(os.path.join(LISTS, a.words[0] + ".jsonl"))
    if not rec.head:
        raise E.Refused("no list of a sitting %s in %s" % (a.words[0], LISTS))
    name = "%s_%s" % (a.words[0], datetime.datetime.now().strftime("%H%M%S"))
    with G.Game() as g:
        src = load_copy(g, rec.head["base"], name)
        if sha(src) != rec.head["base_sha256"]:
            raise E.Refused("the save %s has changed since the list began" % rec.head["base"])
        q, ids = again(g, rec)
        if any(k != v for k, v in ids.items()):
            raise E.Refused("the game gave the new regions other numbers (%s), so this list cannot go on. The edits stand in the game; "
                            "keep it with replay --save-as and start a new list from that save" % ids)
        keep_planet(g, q)
    session(sitting=a.words[0], list=os.path.basename(rec.path), save=name, game=a.game)
    print("the sitting %s goes on, on the copy '%s'" % (a.words[0], name))


def cmd_replay(a):
    rec = R.Record(a.words[0])
    with G.Game() as g:
        q = again(g, rec)[0]
        if a.save_as:
            import game_paths
            from types import SimpleNamespace
            from modcheck import reviewmap
            got = reviewmap.save_keeper(SimpleNamespace(call=lambda t, **k: g.call(t, **k)), a.save_as, saves=game_paths.SAVES)
            if not got["ok"]:
                raise G.GameSays("the save was not made: %s" % got)
            print("saved as %s" % a.save_as)
    summary(Q.check(q))


def stops():
    with open(TOUR, encoding="utf-8") as fh:
        return json.load(fh)["stops"]


def find_stop(word):
    ss = stops()
    hit = [s for s in ss if s["id"] == word] or [s for s in ss if word.lower() in s["id"]]
    if len(hit) != 1:
        raise E.Refused("the stops are: %s" % ", ".join(s["id"] for s in ss))
    return hit[0]


TOUR_HEAD = """# The tour of the planet: %d stops, worst first

What to look at with the user, what is wrong there, and the pick to offer. Offer it; the user decides. The commands are on
`HOW_TO_RUN_A_SITTING.md` beside this page. A picture before (and after, where a command does the pick) is in
`D:\\ClaudeWork\\art\\map_table-2026-12-28\\tour\\<stop>_before.png` and `<stop>_after.png`; that folder is cleared after 30 days.
This page is written by `./maptable tour --page` from `tour.json`: change that file, never this one.
"""


def tour_page(ss):
    """The tour as a page to read."""
    out = [TOUR_HEAD % len(ss)]
    for i, s in enumerate(ss, 1):
        out.append("## %d. %s\n" % (i, s["title"]))
        out.append("- See it: `./maptable go %s` (tile %d)" % (s["id"], s["tile"]))
        out.append("- What is wrong: %s" % s["wrong"])
        out.append("- My pick: %s" % s["pick"])
        out.append("- Do it: " + ("`./maptable take %s --said \"<the user's words>\"`; take it back: `./maptable undo %s`" % (s["id"], s["id"])
                                  if s.get("do") else "no command does the whole pick"))
        for n, (tile, what) in enumerate(s.get("places", []), 1):
            out.append("  - `./maptable go %s %d` (tile %d): %s" % (s["id"], n, tile, what))
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def cmd_tour(a):
    if a.page:
        page = os.path.join(os.path.dirname(TOUR), "TOUR.md")
        with open(page, "w", encoding="utf-8") as fh:
            fh.write(tour_page(stops()))
        print("written: %s" % page)
        return
    rec = the_list() if session().get("list") else None
    done = {s["id"] for s in stops() if rec and rec.live_of(s["id"])}
    for i, s in enumerate(stops(), 1):
        print("%2d. %s%s\n    %s\n    my pick: %s" % (i, s["id"], "  (DONE)" if s["id"] in done else "", s["wrong"], s["pick"]))


def cmd_go(a):
    w = " ".join(a.words)
    with G.Game() as g:
        if w.isdigit() or w == "here":
            t = g.selected() if w == "here" else int(w)
            g.look(t, a.altitude or NEAR)
            print("the camera is on tile %s" % t)
            return
        s = find_stop(a.words[0])
        more = s.get("places", [])
        if a.words[1:]:
            if not a.words[1].isdigit() or not 1 <= int(a.words[1]) <= len(more):
                raise E.Refused("%s has %d places: maptable go %s <1-%d>" % (s["id"], len(more), s["id"], len(more)))
            tile, what = more[int(a.words[1]) - 1]
            g.look(tile, a.altitude or NEAR)
            print("place %s of %d, tile %d: %s" % (a.words[1], len(more), tile, what))
            return
        g.look(s["tile"], a.altitude or s.get("altitude", NEAR))
    print("%s\n  wrong: %s\n  my pick: %s" % (s["title"], s["wrong"], s["pick"]))
    if s.get("do"):
        print("  to do it: maptable take %s --said \"<the user's words>\"" % s["id"])
    for i, (tile, what) in enumerate(more, 1):
        print("  maptable go %s %d: tile %d, %s" % (s["id"], i, tile, what))


def cmd_take(a):
    s = find_stop(a.words[0])
    if not s.get("do"):
        raise E.Refused("%s has no pick that a command can do: %s" % (s["id"], s["pick"]))
    with G.Game() as g:
        g.look(s["tile"], s.get("altitude", NEAR))
        for words in s["do"]:
            do_edit(g, words, a.said or "", stop=s["id"])


def cmd_shot(a):
    to = os.path.join(G.store("art", "map_table-%s" % datetime.date.today().isoformat()), session().get("sitting", "loose"), a.words[0] + ".png")
    with G.Game() as g:
        print(g.picture(to))


def cmd_land(a):
    rec = the_list()
    rel = os.path.relpath(rec.path, REPO)
    r = subprocess.run([os.path.join(REPO, "publish"), "-m", "map table %s: %d edits of the user's sitting on the planet\n\n"
                        "Direct: the list of edits is data that the sitting makes" % (rec.head["sitting"], len(rec.edits)), "--", rel],
                       cwd=REPO, capture_output=True, text=True, timeout=LAND_S)
    print((r.stdout + r.stderr)[-1500:])
    return r.returncode


COMMANDS = dict(start=cmd_start, resume=cmd_resume, here=cmd_here, check=cmd_check, undo=cmd_undo, list=cmd_list, adopt=cmd_adopt, replay=cmd_replay,
                tour=cmd_tour, go=cmd_go, take=cmd_take, shot=cmd_shot, land=cmd_land)
EDITS = ("biome", "hills", "height", "heat", "rain", "pollution", "river", "road", "mutator", "landmark", "place", "region", "paint")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="maptable", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=sorted(COMMANDS) + list(EDITS), metavar="command")
    ap.add_argument("words", nargs="*")
    ap.add_argument("--said", help="the user's own words for this edit, whole")
    ap.add_argument("--from", dest="save", default=WORLD_SAVE, help="start: the save to copy (default %(default)s)")
    ap.add_argument("--save-as", help="replay: save the planet under this new name after")
    ap.add_argument("--page", action="store_true", help="tour: write TOUR.md from tour.json")
    ap.add_argument("--altitude", type=float, help="go: 125 is closest, 1100 is the whole globe")
    ap.add_argument("--game", help="the game to talk to (default: the one of the open sitting, else ArchBig)")
    a, more = ap.parse_known_args(argv)
    if any(not m[1:2].isdigit() for m in more):
        ap.error("unknown option %s" % more[0])
    a.words += more                                       # `height here -200`: a number, not an option
    a.game = a.game or session().get("game") or "ArchBig"
    G.use_game(a.game)
    try:
        if a.command in EDITS:
            with G.Game() as g:
                do_edit(g, [a.command] + a.words, a.said)
            return 0
        if a.command in ("start", "resume", "replay", "go", "take", "shot") and not a.words:
            raise E.Refused("say: maptable %s <name>" % a.command)
        return COMMANDS[a.command](a) or 0
    except (E.Refused, R.Broken, P.BadLine, ValueError) as e:
        print("NOT DONE: %s" % e)
        return 2
    except G.GameSays as e:
        print("THE GAME REFUSED: %s" % e)
        return 3


if __name__ == "__main__":
    sys.exit(main())
