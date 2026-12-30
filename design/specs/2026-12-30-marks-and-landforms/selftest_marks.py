#!/usr/bin/env python3
"""selftest_marks.py - build.py, ideas.py and pages.py on small planted planets. Offline: no dump is read, and every
file is written to a temporary folder.

    python3 design/specs/2026-12-30-marks-and-landforms/selftest_marks.py
"""
import contextlib
import csv
import io
import math
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import build as B       # noqa: E402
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


if __name__ == "__main__":
    for test in (the_quarry_goes_to_the_tile_that_holds_a_quarry, a_confluence_has_its_row,
                 how_often_counts_tiles_and_what_leaves_names_the_called_out_kinds):
        try:
            test()
        except Exception as e:                       # a crash is a failed test, and the others still run
            chk(False, "%s raised %r" % (test.__name__, e))
    print("%d failed" % len(FAILS))
    sys.exit(1 if FAILS else 0)
