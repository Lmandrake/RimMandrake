#!/usr/bin/env python3
"""selftest_marks.py - build.py, ideas.py and pages.py on small planted planets, and the hand-written names and islands on
the dump of the walk of 2026-12-30. Offline: no game is needed, and every file is written to a temporary folder.

    python3 design/specs/2026-12-30-marks-and-landforms/selftest_marks.py
"""
import contextlib
import csv
import io
import math
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import build as B       # noqa: E402
import maps             # noqa: E402
import pages            # noqa: E402

FAILS = []


def chk(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


class Ring(object):
    """n tiles spread over the sphere; each neighbours the tile before and after it, and the tiles that `links` adds."""

    def __init__(self, n, links=()):
        gold = math.pi * (3 - math.sqrt(5))
        self.vec = []
        for k in range(n):
            z = 1 - (2 * k + 1) / float(n)
            r = math.sqrt(1 - z * z)
            self.vec.append((r * math.cos(gold * k), r * math.sin(gold * k), z))
        self.nb = [[(k - 1) % n, (k + 1) % n] for k in range(n)]
        for a, b in links:
            for x, y in ((a, b), (b, a)):
                if y not in self.nb[x]:
                    self.nb[x].append(y)

    def neighbours(self, t):
        return self.nb[t]


def planet(tiles, links=()):
    return B.P.Planet({t.id: t for t in tiles}, geom=Ring(len(tiles), links))


@contextlib.contextmanager
def read_as(p):
    keep = B.P.read_dump
    B.P.read_dump = lambda folder: p
    try:
        yield
    finally:
        B.P.read_dump = keep


def built(p):
    """Run build.py and pages.py on the planet p -> (the rows of table.csv, {page file name: text})."""
    keep = B.HERE, pages.HERE, sys.argv
    with tempfile.TemporaryDirectory() as tmp, read_as(p), contextlib.redirect_stdout(io.StringIO()):
        B.HERE, pages.HERE, sys.argv = tmp, tmp, ["build.py"]
        try:
            B.main()
            pages.main()
            with open(os.path.join(tmp, "table.csv"), encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            texts = {}
            for name in os.listdir(os.path.join(tmp, "biomes")):
                with open(os.path.join(tmp, "biomes", name), encoding="utf-8") as fh:
                    texts[name] = fh.read()
        finally:
            B.HERE, pages.HERE, sys.argv = keep
    return rows, texts


def with_world(tiles, links=()):
    with read_as(planet(tiles, links)):
        return B.World("planted")


def leaving(page):
    return page.split("## What leaves this biome's tiles")[1].split("## What a rule sets here")[0]


def line_of(text, start):
    return next((x for x in text.splitlines() if x.startswith(start)), "")


def the_quarry_goes_to_the_tile_that_holds_a_quarry():
    # tile 0 comes first in the fixed order h(): an ore tile with a named cavern must not count as holding a quarry
    ore = B.P.Tile(0, B.I.W, hills=4, mutators=["MineralRich"], landmark=("Cavern", "Lion Cave", False))
    quarry = B.P.Tile(1, B.I.W, hills=4, mutators=["AncientQuarry"], landmark=("AncientQuarry", "Old Diggings", False))
    flat = [B.P.Tile(k, B.I.W) for k in range(2, 8)]
    keep = B.ORDER, B.CALLED["old_quarry"]
    B.ORDER, B.CALLED["old_quarry"] = ["old_quarry"], (1, keep[1][1])
    try:
        with read_as(planet([ore, quarry] + flat)):
            got = B.place_called(B.World("planted"))
    finally:
        B.ORDER, B.CALLED["old_quarry"] = keep
    chk([(t, name) for _, t, _, _, name in got] == [(1, "Old Diggings")], "the old quarry goes to the quarry tile and keeps its name, not to the ore tile: %s" % got)


def a_confluence_has_its_row():
    tiles = [B.P.Tile(k, B.I.W, dist=5) for k in range(40)]
    tiles[0] = B.P.Tile(0, B.I.W, dist=5, rivers={1: "River", 2: "River", 39: "River"})
    for k, d in ((1, 4), (2, 6), (39, 6)):
        tiles[k] = B.P.Tile(k, B.I.W, dist=d, rivers={0: "River"})
    for k in (10, 25):
        tiles[k] = B.P.Tile(k, B.I.W, mutators=["RSW_SarlaccLair"], landmark=("RSW_Sarlacc", "Pit %d" % k, False))
    rows, _ = built(planet(tiles, links=[(0, 2)]))
    got = [(r["class"], r["count_after"]) for r in rows if r["kind"] == "RiverConfluence" and r["type"] == "mutator"]
    chk(got == [("PHYSICS", "1")], "a tile with three river links gives one RiverConfluence row with count_after 1: %s" % got)


def how_often_counts_tiles_and_what_leaves_names_the_called_out_kinds():
    tiles = []

    def add(biome, n, hills=1, mutators=()):
        for _ in range(n):
            tiles.append(B.P.Tile(len(tiles), biome, hills=hills, mutators=list(mutators)))
    add(B.I.SL, 35, mutators=["AnimalLife_Increased", "PlantLife_Increased"])      # 35 of 100 tiles carry both
    add(B.I.SL, 65)
    add(B.I.CON, 12, hills=5, mutators=["AncientRuins"])                           # impassable: no ruin can be placed
    add(B.I.RC, 6, mutators=["Junkyard", "AncientHeatVent"])
    add(B.I.WAR, 6, mutators=["Junkyard"])
    add(B.I.WS, 6, mutators=["Oasis"])
    add(B.I.LS, 200, mutators=["AncientRuins"])                                    # far more than the 40 the plan places
    tiles[40].landmark = ("RSW_Sarlacc", "Pit", False)                             # build.py counts from at least one landmark
    tiles[40].mutators = ["RSW_SarlaccLair"]
    _, texts = built(planet(tiles))

    often = line_of(texts["GelatinousSlime.md"], "| Richer and poorer maps")
    chk("| 1 map in 3 |" in often, "two kinds on the same 35 of 100 tiles are 1 map in 3: %.110s" % often)
    ruins = leaving(texts["Contagion.md"])
    chk("`AncientRuins` 12: " in ruins and "places 0 " in ruins and "Nothing." not in ruins, "ruins that the plan does not put back are leaving: %r" % ruins)
    some = line_of(leaving(texts["LongShade.md"]), "- `AncientRuins` 200: ")
    chk("places " in some and "places 0 " not in some, "a partly refilled kind names today's count and the placed count: %r" % some)
    for page, kind in (("RustCathedral.md", "Junkyard"), ("RustCathedral.md", "AncientHeatVent"), ("Warscar.md", "Junkyard"), ("WeepingStones.md", "Oasis")):
        line = line_of(leaving(texts[page]), "- `%s` 6: " % kind)
        chk("folds into this biome" in line, "%s: %s folds here by the hand note: %r" % (page, kind, line))


def a_name_goes_with_its_place():
    cavern = lambda k, biome=B.I.ROT: B.P.Tile(k, biome, hills=4, mutators=["Cavern"])
    w = with_world([cavern(0), cavern(1), cavern(2, B.I.ICE), cavern(3), B.P.Tile(4, B.I.ROT, hills=4)] + [B.P.Tile(k, B.I.W) for k in range(5, 40)])
    near, far = sorted((1, 3), key=lambda t: float(w.tiles_apart(t, [4])[0]))
    row = lambda t, name, biome=B.I.ROT: dict(tile=str(t), kind="Great cavern", name=name, why="", biome=biome)
    spare = lambda name, biome: dict(kind="Great cavern", biome=biome, name=name, why="")
    mark = lambda t, kept="": ("great_cavern", t, ["Cavern"], "Cavern", kept)
    names = [row(0, "Stays"), row(4, "Moves"), row(2, "Of the Rot")]
    spares = [spare("Stays", "any"), spare("Any Land", "any"), spare("Of the Ice", B.I.ICE)]
    four = lambda today, by_hand=(): dict(zip("0 near far ice".split(), B.name_marks(w, [mark(0), mark(near), mark(far, today), mark(2)], names, spares, by_hand=by_hand)))
    got = four("The Old Lion", by_hand={"The Old Lion"})
    chk(got["0"] == ("Stays", "written for this tile"), "a mark on its old tile keeps its name: %s" % (got["0"],))
    chk(got["far"] == ("The Old Lion", "on the tile today"), "a tile with a name that a person wrote keeps it: %s" % (got["far"],))
    chk(four("Any Land")["far"] == ("Any Land", "on the tile today"), "a name of our own lists that an earlier stamp put on the tile stays there: %s" % (four("Any Land")["far"],))
    rolled = four("Hardy Lion Tunnel")["far"]
    chk(rolled[0] in ("Of the Rot", "Any Land"), "a name of the random name maker does not stay; the tile gets a name of our own lists: %s" % (rolled,))
    chk(got["near"] == ("Moves", "moved from tile 4"), "the name of a mark that left tile 4 goes to the nearest mark of its kind and biome: %s" % (got["near"],))
    stamped = B.name_marks(w, [mark(0), mark(2, "Of the Rot")], names, spares)
    chk(stamped[1] == ("Of the Ice", "spare"), "a name of the Rot that an earlier stamp put on a tile leaves when the tile turns to ice: %s" % (stamped[1],))
    chk(got["ice"] == ("Of the Ice", "spare"), "a name of the Rot does not stay on a tile that turned to ice; the spare of the ice does: %s" % (got["ice"],))
    two = B.name_marks(w, [mark(1), mark(3)], [row(4, "Moves")], [])
    chk(two[0 if near == 1 else 1][0] == "Moves" and ("", "") in two, "the nearer of two marks takes the one name, and the other gets none: %s" % two)
    try:
        B.check_names(w, [mark(1), mark(3)], two)
        chk(False, "a mark with no name stops the build")
    except SystemExit as e:
        chk("1 x Great cavern, RM_TheRot" in str(e), "a mark with no name stops the build and says which name to write: %s" % str(e).splitlines()[-1])


def an_island_of_the_file_keeps_its_mark():
    isle = dict(tile="7", kind="Oasis", mutators="RM_LoneIsland;Oasis", landmark="Oasis", name="Isle")
    keep = B.ORDER
    B.ORDER = []
    try:
        for biome, want in ((B.I.SCR, [("oasis", 7, "Isle")]), (B.I.GREY, [])):
            w = with_world([B.P.Tile(k, biome if k == 7 else B.I.GREY) for k in range(39)] + [B.P.Tile(39, B.I.W)])
            got = [(key, t, name) for key, t, _, _, name in B.place_called(w, [isle])]
            chk(got == want, "island tile 7 as %s gives %s: %s" % (biome, want, got))
    finally:
        B.ORDER = keep


def the_famous_and_the_roadside_show_from_the_start():
    tiles = [B.P.Tile(k, B.I.W) for k in range(40)]
    w = with_world(tiles)
    day = next(t for t in range(1, 39) if w.p.arc(t) < 80 and w.p.arc(t + 1) < 90)
    night = next(t for t in range(1, 39) if w.p.arc(t) > 100 and abs(t - day) > 2)
    for t in (day + 1, night):
        w.T[t].roads = {t - 1: "DirtRoad"}
    lone = next(t for t in range(1, 39) if w.p.arc(t) < 90 and not any(w.T[n].roads for n in [t] + w.p.near(t)))
    got = [B.shown(w, "oasis", lone), B.shown(w, "ruins", lone), B.shown(w, "ruins", day), B.shown(w, "ruins", night)]
    chk(got == ["famous", "found", "road", "found"], "an oasis, ruins far from a road, ruins beside a road of the day side, ruins on a road of the dark side: %s" % got)


def every_called_out_kind_has_its_colour_and_word_on_the_map():
    """maps.draw() runs with the picture writing stubbed, once for each kind that build.py can place."""
    seas = {1: B.P.TWILIGHT, 2: B.P.GREY, 3: "RM_TheScald"}
    w = with_world([B.P.Tile(k, seas.get(k, B.I.W)) for k in range(40)])
    hand = {i["key"] for i in B.I.IDEAS if i["cls"] == "CALLED OUT" and i["rule"] == "keep_today" and i["mutators"]}
    kinds = set(B.CALLED) | hand | {B.KEY[r["kind"]] for r in B.read_rows("islands.csv")}
    dots, legends, faults = [], {}, []
    keep = maps.dots, maps.legend, maps.flatmap.discs, maps.flatmap.close, maps.flatmap.beside
    maps.dots = lambda w, path, marks, radius: dots.extend(marks)
    maps.legend = lambda path, title, items: legends.update({os.path.basename(path): items})
    maps.flatmap.discs = maps.flatmap.close = maps.flatmap.beside = lambda *a, **k: None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for kind in sorted(kinds):
                del dots[:]
                try:
                    maps.draw(w, {"coast": {}, "relief": {}}, [(kind, 0, [], None, "")], tmp)
                except KeyError as e:
                    faults.append("%s: no entry for %s" % (kind, e))
                    continue
                if len(dots) != 1 or dots[0][1] not in [c for c, _ in legends["marks_after.png"]]:
                    faults.append("%s: its dot colour is not in the key" % kind)
    finally:
        maps.dots, maps.legend, maps.flatmap.discs, maps.flatmap.close, maps.flatmap.beside = keep
    chk(len(kinds) > len(B.CALLED) and not faults, "maps.draw gives each of the %d placeable kinds a dot whose colour the key names: %s" % (len(kinds), faults))


CANON = re.compile(r"sarlacc|\b(jawa|hutt|tusken|sith|jedi|krayt|bantha|wookiee|rakatan?|tatooine|dewback|droid|sandcrawler|twi'?lek|geonosian|stormtrooper)s?\b", re.I)


def name_faults(rows, taken=()):
    """rows: [(kind, name)] -> the faults of a list of place names."""
    seen, out = {n.casefold() for n in taken}, []
    for kind, name in rows:
        if not name.strip():
            out.append("%s with no name" % kind)
        elif name.casefold() in seen:
            out.append("'%s' stands twice" % name)
        if CANON.search(name) and "arlacc" not in kind:
            out.append("'%s' is a Star Wars name on a %s" % (name, kind))
        seen.add(name.casefold())
    return out


def random_names_on(w, rows):
    """rows: [(kind, name)] -> the names that a landmark of the planet carries today and that no person wrote."""
    by_hand = {n.casefold() for n in B.hand_written_landmark_names()}
    rolled = {s.landmark[1].casefold() for s in w.T.values() if s.landmark and s.landmark[1]} - by_hand
    return [name for _, name in rows if name.casefold() in rolled]


def island_faults(w, r):
    t, out = int(r["tile"]), []
    if w.T[t].biome != {"Twilight Sea": B.P.TWILIGHT, "Grey Sea": B.P.GREY}[r["sea"]]:
        out.append("tile %d is not the %s today" % (t, r["sea"]))
    if any(n not in w.sea for n in w.p.near(t)):
        out.append("tile %d has land beside it" % t)
    if t in w.sea and w.shore_dist[t] < 4:
        out.append("tile %d is fewer than 4 steps from a coast of today" % t)
    if r["kind"] not in B.KEY or r["biome"] not in B.I.ALL_LAND or not r["reason"]:
        out.append("tile %d: its kind, its biome or its reason is wrong" % t)
    return out


def the_names_and_the_islands_of_the_plan_hold():
    w = B.World(os.path.join(HERE, "planet_walk_2026-12-30"))
    names, spares, islands = (B.read_rows(f) for f in ("names.csv", "names_spare.csv", "islands.csv"))
    called = B.place_called(w, islands)
    named = B.name_marks(w, called, names, spares, islands)
    marks = [(B.kind_of(key, muts), name) for (key, _, muts, _, _), (name, _) in zip(called, named)]
    towns = [o.get("name") or o["label"] for o in w.p.places] + [r["name"] for r in w.p.regions.values()]
    rest = [(r["kind"], r["name"]) for r in spares + islands]
    faults = name_faults(marks + rest, towns)
    chk(len(called) == 275 and not faults, "each of the %d called-out marks has one name, and no name repeats among marks, spares, islands, towns and regions: %s" % (len(called), faults))
    kept = [n for _, n in marks if n in B.hand_written_landmark_names()]
    chk(not random_names_on(w, marks + rest) and len(kept) == 7, "no mark, spare or island holds a name of the random name maker, and the 7 dead sarlaccs that a person named keep their names: %s; %s" % (random_names_on(w, marks + rest), kept))
    planted = random_names_on(w, [("Giant bones", "Delistia Oasis"), ("Dead sarlacc", "The Gaping Doom"), ("Oasis", "Eight Buckets")])
    chk(planted == ["Delistia Oasis"], "a planted name of the random name maker is a fault, and two written names are none: %s" % planted)
    faults = name_faults([("Oasis", "Eight Buckets"), ("Ruins", "eight buckets"), ("Ruins", ""), ("Ruins", "Jawa Rest"), ("Ruins", "Shutter Town")])
    chk(len(faults) == 3, "a planted repeat, an empty name and a Star Wars name are three faults, and a plain name is none: %s" % faults)
    with open(os.path.join(HERE, "called_out_tiles.csv"), encoding="utf-8") as fh:
        chk([(int(r["tile"]), r["name"]) for r in csv.DictReader(fh)] == [(c[1], n) for c, (_, n) in zip(called, marks)], "called_out_tiles.csv carries the tile and the name that build.py gives each mark")
    faults = [f for r in islands for f in island_faults(w, r)]
    chk(6 <= len(islands) <= 10 and not faults, "each of the %d island tiles is sea today with sea on every side, 4 steps or more from a coast: %s" % (len(islands), faults))
    shore = next(t for t in w.p.near(w.coastal[0]) if t in w.sea)
    chk(island_faults(w, dict(islands[0], tile=str(shore))) != [] and island_faults(w, dict(islands[0], tile=str(w.coastal[0]))) != [], "an island planted beside a coast, or on land, is a fault")


if __name__ == "__main__":
    for test in (the_quarry_goes_to_the_tile_that_holds_a_quarry, a_confluence_has_its_row,
                 how_often_counts_tiles_and_what_leaves_names_the_called_out_kinds, a_name_goes_with_its_place,
                 an_island_of_the_file_keeps_its_mark, the_famous_and_the_roadside_show_from_the_start,
                 the_names_and_the_islands_of_the_plan_hold, every_called_out_kind_has_its_colour_and_word_on_the_map):
        try:
            test()
        except Exception as e:                       # a crash is a failed test, and the others still run
            chk(False, "%s raised %r" % (test.__name__, e))
    print("%d failed" % len(FAILS))
    sys.exit(1 if FAILS else 0)
