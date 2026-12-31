#!/usr/bin/env python3
"""Selftest of the Map Table, offline: tile lines, tile words, each kind of edit, the list with undo and replay, and every
ruling red on its planted fault and green on a clean planet. No game, no bridge.
Run: python3 src/RimMandrake/Utils/maptable/selftest_maptable.py"""
import contextlib
import io
import json
import math
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cli                                                                                                         # noqa: E402
import edits as E                                                                                                  # noqa: E402
import planet as P                                                                                                 # noqa: E402
import promises as Q                                                                                               # noqa: E402
import record as R                                                                                                 # noqa: E402

sys.path.insert(0, P.UTILS)
import worldgeom                                                                                                   # noqa: E402
from world_physics_audit import t_intent                                                                           # noqa: E402

GEOM = worldgeom.Geometry(21872)
DARK = "RM_Abyss"


def clean():
    """A planet that keeps every ruling: sand by day, the Scald's circle, one sea, one river out of the Scald to that sea."""
    p = P.Planet({}, geom=GEOM)
    for t in range(GEOM.n):
        arc = p.arc(t)
        off = math.degrees(math.acos(max(-1, min(1, sum(float(a) * b for a, b in zip(GEOM.vec[t], Q.SCALD_CENTRE))))))
        biome, elev = ("RM_Stillsand", 100.0) if arc < 90 else (DARK, 100.0)
        if off < 15:
            biome, elev = P.SCALD, -350.0
        p.tiles[t] = P.Tile(t, biome, elev, 1, round(t_intent(arc, elev), 1), region=1)
    p.regions = {1: dict(uniqueID=1, name="Sand", **{"def": "Desert"}), 2: dict(uniqueID=2, name="Rock", **{"def": "Desert"})}
    p.places = [dict(id=5, tile=near_arc(p, 60), faction="OutlanderCivil", name="Tolla", isSettlement=True, layer="Surface", **{"def": "Settlement"})]
    return p


def near_arc(p, arc, biome=None, skip=()):
    """The tile nearest an arc on the side of the planet away from the Scald."""
    ok = [t for t in range(GEOM.n) if GEOM.vec[t][2] > 0.2 and t not in skip and (biome is None or p.tiles[t].biome == biome)]
    return min(ok, key=lambda t: abs(p.arc(t) - arc))


CLEAN = clean()
SHORE = min(t for t, s in CLEAN.tiles.items() if s.biome != P.SCALD and any(CLEAN.tiles[n].biome == P.SCALD for n in CLEAN.near(t)))
WATER = min(n for n in CLEAN.near(SHORE) if CLEAN.tiles[n].biome == P.SCALD)
SAND = near_arc(CLEAN, 45)


def way(a, n):
    """n tiles in a line from a over sand, each touching the next."""
    out = [a]
    while len(out) < n:
        out.append(next(x for x in CLEAN.near(out[-1]) if CLEAN.tiles[x].biome not in P.SEAS and x not in out
                        and not any(y in out[:-1] for y in CLEAN.near(x))))
    return out


def edited(p, change):
    return p.with_tiles(change)


def touched(p, t, **kw):
    s = p.tiles[t].copy()
    for k, v in kw.items():
        setattr(s, k, v)
    return p.with_tiles({t: s})


def with_places(p, *rows):
    q = p.with_tiles({})
    q.places = p.places + [dict(id=90 + i, isSettlement=True, layer="Surface", faction="Pirate", **{"def": "Settlement"}, **r) for i, r in enumerate(rows)]
    return q


def raw_river(p, tiles, dists):
    """A river written as it is, right or wrong."""
    new = {t: p.tiles[t].copy() for t in tiles}
    for a, b in zip(tiles, tiles[1:]):
        new[a].rivers[b] = new[b].rivers[a] = "Creek"
    for t, d in zip(tiles, dists):
        new[t].dist = d
    for s in new.values():
        s.mutators = s.mutators + [("Headwater", "River", "RiverConfluence")[len(s.rivers) - 1]]
    return p.with_tiles(new)


def two_seas(p):
    t = near_arc(p, 70)
    a, b = p.near(t)[0], p.near(t)[2]
    return touched(touched(p, a, biome=P.GREY, elev=-50.0), b, biome=P.TWILIGHT, elev=-50.0)


def sea_and_river_out(p):
    w = way(SAND, 3)
    q = touched(p, w[0], biome=P.GREY, elev=-50.0)
    return raw_river(q, w, (2, 1, 0))


def one_ended(p):
    s = p.tiles[SAND].copy()
    s.roads[p.near(SAND)[0]] = "DirtRoad"
    return p.with_tiles({SAND: s})


def open_sea_port(p):
    t = near_arc(p, 70)
    q = p.with_tiles({n: P.Tile(n, P.TWILIGHT, -300.0, 1, p.tiles[n].heat, region=1) for n in p.ring(t, 2)})
    return touched(q, t, landmark=("Harbor", "Lost Pier", False))


def side_river(p):
    w = way(SAND, 6)
    q = raw_river(p, w, (5, 4, 3, 2, 1, 0))
    return q.with_tiles(E.river_add(q, [next(n for n in p.near(w[2]) if n not in w), w[2]]))


AWAY = way(SHORE, 4)
COLD = near_arc(CLEAN, 130)
NIGHT_RAIN = near_arc(CLEAN, 95)
#        ruling: a planet that breaks it, made from the clean one
PLANTS = {
    "scald-rivers-flow-out": lambda p: raw_river(p, AWAY, (0, 1, 2, 3)),
    "no-river-through-the-scald": lambda p: raw_river(p, [next(n for n in p.near(WATER) if n != SHORE and p.tiles[n].biome != P.SCALD), WATER, SHORE], (2, 1, 0)),
    "boiling-river-leaves-by-a-low-gap": lambda p: touched(raw_river(p, [WATER, SHORE], (1, 0)), SHORE, hills=4),
    "no-river-climbs": lambda p: touched(raw_river(p, way(SAND, 3), (2, 1, 0)), way(SAND, 3)[2], elev=400.0),
    "no-river-past-74": lambda p: raw_river(p, way(near_arc(p, 78), 2), (1, 0)),
    "river-has-a-direction": lambda p: raw_river(p, way(SAND, 3), (1, 1, 0)),
    "rivers-end-in-the-other-seas": sea_and_river_out,
    "links-have-two-ends": one_ended,
    "river-is-on-the-map-too": lambda p: touched(raw_river(p, way(SAND, 3), (2, 1, 0)), way(SAND, 3)[1], mutators=["VEE_DryRiver"]),
    "no-modern-road-in-the-cold": lambda p: p.with_tiles(E.road_add(p, [COLD, p.near(COLD)[0]], "DirtRoad")),
    "the-start-has-its-name": lambda p: with_places(p, dict(tile=Q.START_TILES[0], name="Colony")),
    "sea-is-water-and-land-is-not": lambda p: touched(p, SAND, elev=-5.0),
    "scald-stays-a-circle": lambda p: touched(p, SAND, biome=P.SCALD, elev=-350.0),
    "no-tile-between-two-seas": two_seas,
    "no-wastes-in-the-dark": lambda p: touched(p, near_arc(p, 95), biome="RM_Wastes"),
    "radiation-is-of-the-wastes": lambda p: touched(p, SAND, mutators=[Q.RADIATION]),
    "greentide-is-by-a-river": lambda p: touched(p, SAND, biome="RM_Greentide"),
    "no-rain-in-the-dark": lambda p: touched(p, NIGHT_RAIN, rain=12.0, hills=4),
    "rain-has-an-excuse": lambda p: touched(p, SAND, rain=12.0),
    "heat-follows-the-sun": lambda p: touched(p, SAND, heat=5.0),
    "only-our-biomes": lambda p: touched(p, SAND, biome="ExtremeDesert"),
    "no-donor-landmark-or-mutator": lambda p: touched(p, SAND, mutators=["VEE_Cenotes"]),
    "settlement-can-live": lambda p: with_places(p, dict(tile=p.places[0]["tile"], name="Second")),
    "names-are-not-repeated": lambda p: with_places(p, dict(tile=SAND, name="tolla")),
    "every-mark-is-true-of-its-tile": open_sea_port,
    "no-geysers-at-the-terminator": lambda p: touched(p, near_arc(p, 88), mutators=["SteamGeysers_Increased"]),
    "no-dunes-at-the-start": lambda p: touched(p, p.near(Q.START_TILES[0])[0], mutators=["Dunes"]),
}
# A tile each planted fault must name, even if it also affects other tiles.
FAULT_TILE = {
    "scald-rivers-flow-out": SHORE,
    "no-river-through-the-scald": WATER,
    "boiling-river-leaves-by-a-low-gap": SHORE,
    "no-river-climbs": way(SAND, 3)[1],
    "no-river-past-74": near_arc(CLEAN, 78),
    "river-has-a-direction": min(way(SAND, 3)[:2]),
    "rivers-end-in-the-other-seas": SAND,
    "links-have-two-ends": SAND,
    "river-is-on-the-map-too": way(SAND, 3)[1],
    "no-modern-road-in-the-cold": min((COLD, CLEAN.near(COLD)[0]), key=lambda t: (CLEAN.tiles[t].heat, t)),
    "the-start-has-its-name": Q.START_TILES[0],
    "sea-is-water-and-land-is-not": SAND,
    "scald-stays-a-circle": SAND,
    "no-tile-between-two-seas": near_arc(CLEAN, 70),
    "no-wastes-in-the-dark": NIGHT_RAIN,
    "radiation-is-of-the-wastes": SAND,
    "greentide-is-by-a-river": SAND,
    "no-rain-in-the-dark": NIGHT_RAIN,
    "rain-has-an-excuse": SAND,
    "heat-follows-the-sun": SAND,
    "only-our-biomes": SAND,
    "no-donor-landmark-or-mutator": SAND,
    "settlement-can-live": CLEAN.places[0]["tile"],
    "names-are-not-repeated": SAND,
    "every-mark-is-true-of-its-tile": near_arc(CLEAN, 70),
    "no-geysers-at-the-terminator": near_arc(CLEAN, 88),
    "no-dunes-at-the-start": CLEAN.near(Q.START_TILES[0])[0],
}
#        what looks like a fault and is not
RIGHT = {
    "the Scald at -350 m": lambda p: p,
    "a river from the shore of the Scald outward": lambda p: raw_river(p, AWAY, (3, 2, 1, 0)),
    "a side river that joins a longer one": lambda p: side_river(p),
    "rain on a mountain by day": lambda p: touched(p, SAND, rain=60.0, hills=4),
    "a harbour on the shore": lambda p: touched(p, SHORE, mutators=["RM_SeaCoast", "Harbor"], landmark=("Harbor", "Pier", False)),
    "radiation on Wastes by day": lambda p: touched(p, SAND, biome="RM_Wastes", mutators=[Q.RADIATION]),
    "the dead highway in the cold": lambda p: p.with_tiles(E.road_add(p, [COLD, p.near(COLD)[0]], "AncientAsphaltHighway")),
    "the start under its own name": lambda p: with_places(p, dict(tile=Q.START_TILES[0], name=Q.START_NAME)),
    "dunes far from the start": lambda p: touched(p, SAND, mutators=["Dunes"]),
}


class Rulings(unittest.TestCase):
    def test_clean_planet_breaks_nothing(self):
        self.assertEqual(Q.check(CLEAN), {})

    def test_every_ruling_has_a_planted_fault(self):
        self.assertEqual(sorted(r["name"] for r in Q.RULINGS), sorted(PLANTS))

    def test_each_planted_fault_turns_its_ruling_red(self):
        for name, plant in PLANTS.items():
            with self.subTest(name):
                got = Q.check(plant(CLEAN), [name])
                self.assertIn(name, got)
                self.assertIn(FAULT_TILE[name], [t for t, _ in got[name]], got)

    def test_night_rain_names_the_tile_that_got_rain(self):
        ruling = "no-rain-in-the-dark"
        got = Q.check(PLANTS[ruling](CLEAN), [ruling])
        self.assertEqual([t for t, _ in got.get(ruling, [])], [NIGHT_RAIN])

    def test_wastes_with_no_radiation_at_all_is_one_fault(self):
        got = Q.check(touched(CLEAN, SAND, biome="RM_Wastes"))
        self.assertEqual([t for t, _ in got.pop("radiation-is-of-the-wastes")], [SAND])
        self.assertEqual(got, {})

    def test_modern_road_crossing_the_cold_line_names_the_cold_tile(self):
        a, b = sorted((COLD, CLEAN.near(COLD)[0]))
        p = touched(touched(CLEAN, a, heat=-9), b, heat=-11)
        p = p.with_tiles(E.road_add(p, [a, b]))
        self.assertEqual([t for t, _ in Q.check(p, ["no-modern-road-in-the-cold"]).get("no-modern-road-in-the-cold", [])], [b])

    def test_right_things_stay_green(self):
        for name, make in RIGHT.items():
            with self.subTest(name):
                self.assertEqual(Q.check(make(CLEAN)), {})

    def test_a_check_that_throws_is_a_fault_not_a_pass(self):
        q = CLEAN.with_tiles({})
        q.places = [dict(isSettlement=True)]
        self.assertIn("NOT READ", Q.check(q, ["settlement-can-live"])["settlement-can-live"][0][1])


class Words(unittest.TestCase):
    def test_line_round_trip(self):
        s = P.Tile(7, "RM_Wastes", 12.5, 4, -3.4, 0, 0.1, 1.5e-05, 9, {3: "Creek"}, {4: "DirtRoad"}, ["B", "A"], ("Bay", "A|b; c: 50%", True), 71)
        self.assertEqual(P.Tile.parse(s.line()), s)
        self.assertEqual(len(s.line().split("|")), 14)
        with self.assertRaises(P.BadLine):
            P.Tile.parse("7|RM_Wastes|1")

    def test_tile_sets(self):
        p = CLEAN
        self.assertEqual(p.select("here", 9), [9])
        self.assertEqual(len(p.select("here+1", 9)), 1 + len(p.near(9)))
        self.assertEqual(p.select("9,3,9"), [9, 3])
        self.assertEqual(p.select("3-5"), [3, 4, 5])
        self.assertTrue(all(p.arc(t) > 100 for t in p.select("biome:rm_abyss&arc>100")))
        self.assertEqual(p.select("place:tolla"), [p.places[0]["tile"]])
        self.assertEqual(p.select("elev<0"), [t for t in sorted(p.tiles) if p.tiles[t].elev < 0])
        self.assertEqual(p.select("9,3&elev>-9999"), [9, 3])
        self.assertEqual(p.select("3-6&!4"), [3, 5, 6])
        for bad in ("here", "region:Nowhere", "colour:red", "99999", "mood>3"):
            with self.assertRaises(ValueError, msg=bad):
                p.select(bad)

    def test_short_names(self):
        known = {"RM_Abyss", "RM_TheRot", "RUT_Umbra", "VEE_Cenotes"}
        for said, is_ in (("abyss", "RM_Abyss"), ("The Rot", "RM_TheRot"), ("rot", "RM_TheRot"), ("umbra", "RUT_Umbra"), ("Nonsense", "Nonsense")):
            self.assertEqual(cli.full_name(said, known), is_)
        with self.assertRaises(E.Refused):
            cli.full_name("abyss", {"RM_Abyss", "RSW_Abyss"})


class Edits(unittest.TestCase):
    def test_height_takes_the_heat_with_it(self):
        new = E.height(CLEAN, [SAND], "+1000")[SAND]
        self.assertEqual(new.elev, 1100)
        self.assertAlmostEqual(new.heat, CLEAN.tiles[SAND].heat - 5.5, places=5)
        self.assertEqual(E.height(CLEAN, [SAND], "300")[SAND].elev, 300)
        self.assertAlmostEqual(E.height(CLEAN, [SAND], "300")[SAND].heat, CLEAN.tiles[SAND].heat - 1.1, places=5)
        self.assertEqual(E.height(CLEAN, [SAND], "-40")[SAND].elev, 60)
        with self.assertRaises(E.Refused):
            E.height(CLEAN, [SAND], "-200")

    def test_pollution_is_a_share(self):
        self.assertEqual(E.pollution(CLEAN, [SAND], "0.4")[SAND].pollution, 0.4)
        with self.assertRaises(E.Refused):
            E.pollution(CLEAN, [SAND], "40")

    def test_river_falls_from_source_to_mouth(self):
        w = way(SAND, 5)
        p = CLEAN.with_tiles(E.river_add(CLEAN, [w[0], w[4]]))
        r = p.river(w[0])
        self.assertEqual((p.tiles[w[4]].dist, p.tiles[w[0]].dist), (0, len(r) - 1))
        self.assertEqual(Q.check(p), {})

    def test_a_river_edit_keeps_the_marks_of_the_local_maps_right(self):
        w = way(SAND, 5)
        p = CLEAN.with_tiles(E.river_add(touched(CLEAN, w[1], mutators=["VEE_DryRiver", "Fertile"]), w))
        marks = lambda q: [q.tiles[t].mutators for t in w]
        self.assertEqual(marks(p), [["Headwater"], ["Fertile", "River"], ["River"], ["River"], ["Headwater"]])
        side = next(n for n in CLEAN.near(w[2]) if n not in w)
        q = p.with_tiles(E.river_add(p, [side, w[2]]))
        self.assertEqual(q.tiles[w[2]].mutators, ["RiverConfluence"])
        q = p.with_tiles(E.river_remove(p, [w[1], w[2]]))
        self.assertEqual(marks(q), [["Headwater"], ["Fertile", "Headwater"], ["Headwater"], ["River"], ["Headwater"]])
        q = p.with_tiles(E.river_remove(p, [w[0]], whole=True))
        self.assertEqual(marks(q), [[], ["Fertile"], [], [], []])
        self.assertEqual(Q.check(q), {})

    def test_mend_gives_a_river_its_mark_and_takes_a_stray_one(self):
        w = way(SAND, 3)
        p = touched(raw_river(CLEAN, w, (2, 1, 0)), w[1], mutators=["Fertile"])
        p = touched(p, 9, mutators=["RiverDelta", "Fertile"])
        self.assertEqual({t for t, _ in Q.check(p)["river-is-on-the-map-too"]}, {w[1], 9})
        q = p.with_tiles(E.river_mend(p, sorted(p.tiles)))
        self.assertEqual((q.tiles[w[1]].mutators, q.tiles[9].mutators), (["Fertile", "River"], ["Fertile"]))
        self.assertEqual(Q.check(q), {})
        with self.assertRaises(E.Refused):
            E.river_mend(q, sorted(q.tiles))

    def test_a_mark_in_a_biome_that_shows_no_river_is_a_fault_and_goes(self):
        p = raw_river(CLEAN, [WATER, SHORE, AWAY[1]], (2, 1, 0))               # the first tile is water of the Scald
        self.assertEqual([t for t, _ in Q.check(p)["river-is-on-the-map-too"]], [WATER])
        q = p.with_tiles(E.river_mend(p, sorted(p.tiles)))
        self.assertEqual((q.tiles[WATER].mutators, q.tiles[SHORE].mutators), ([], ["River"]))
        self.assertNotIn("river-is-on-the-map-too", Q.check(q))

    def test_river_turns_round_and_back(self):
        w = way(SAND, 5)
        p = CLEAN.with_tiles(E.river_add(CLEAN, w))
        q = p.with_tiles(E.river_turn(p, w[2]))
        self.assertEqual([q.tiles[t].dist for t in w], [0, 1, 2, 3, 4])
        self.assertEqual([q.with_tiles(E.river_turn(q, w[2])).tiles[t].dist for t in w], [4, 3, 2, 1, 0])

    def test_turn_gives_a_direction_to_a_flat_river(self):
        w = way(SAND, 4)
        p = raw_river(CLEAN, w, (2, 1, 1, 0))
        self.assertIn("river-has-a-direction", Q.check(p))
        self.assertEqual(Q.check(p.with_tiles(E.river_turn(p, w[0], w[3]))), {})

    def triangle(self):
        """Three river tiles that all touch: one link of the loop must fall by two, for the other way round has two steps."""
        a = SAND
        b, c = CLEAN.near(a)[0], next(n for n in CLEAN.near(CLEAN.near(a)[0]) if n in CLEAN.near(a))
        new = {t: CLEAN.tiles[t].copy() for t in (a, b, c)}
        for x, y in ((a, b), (b, c), (c, a)):
            new[x].rivers[y] = new[y].rivers[x] = "Creek"
        return CLEAN.with_tiles(new), a, b, c

    def test_turn_of_a_river_that_splits_and_joins_leaves_no_flat_step(self):
        p, a, b, _ = self.triangle()
        self.assertNotIn("river-has-a-direction", Q.check(p.with_tiles(E.river_turn(p, a, b))))

    def test_a_river_with_a_loop_or_an_old_flat_step_can_still_be_edited(self):
        p, a, b, c = self.triangle()                                     # all three hold 0: flat, as in the star of the Greentide
        flat = p.with_tiles(E.river_remove(p, [c]))
        self.assertEqual((set(flat.tiles[a].rivers), flat.tiles[c].rivers), ({b}, {}))
        q = p.with_tiles(E.river_turn(p, a, b))
        self.assertEqual(sorted(abs(q.tiles[x].dist - q.tiles[y].dist) for x, y in ((a, b), (b, c), (c, a))), [1, 1, 2])
        far = next(n for n in q.near(a) if n not in (b, c) and not any(x in (b, c) for x in q.near(n)))
        self.assertNotIn("river-has-a-direction", Q.check(q.with_tiles(E.river_add(q, [far, a]))))

    def test_an_edit_that_makes_a_flat_step_is_refused(self):
        w = way(SAND, 3)
        p = CLEAN.with_tiles(E.river_add(CLEAN, w))
        new = {t: p.tiles[t].copy() for t in w}
        new[w[0]].dist = new[w[1]].dist
        with self.assertRaisesRegex(E.Refused, "no direction"):
            E._check_river_steps(p, new)

    def test_side_river_joins_and_a_long_branch_lifts_the_river(self):
        w = way(SAND, 6)
        p = CLEAN.with_tiles(E.river_add(CLEAN, w))
        side = next(n for n in CLEAN.near(w[2]) if n not in w)
        self.assertEqual(E.river_add(p, [side, w[2]])[side].dist, p.tiles[w[2]].dist + 1)
        out = [w[5]]                                                   # a branch longer than the zero steps left at the mouth
        while len(out) < 4:
            out.append(next(x for x in CLEAN.near(out[-1]) if x not in w and x not in out))
        q = p.with_tiles(E.river_add(p, out))
        self.assertEqual(q.tiles[out[-1]].dist, 0)
        self.assertGreater(q.tiles[w[0]].dist, q.tiles[w[1]].dist)
        self.assertNotIn("river-has-a-direction", Q.check(q))

    def test_river_against_the_flow_is_refused(self):
        w = way(SAND, 5)
        p = CLEAN.with_tiles(E.river_add(CLEAN, w))
        with self.assertRaises(E.Refused):
            E.river_add(p, [w[3], w[2]])

    def test_river_remove_part_and_whole(self):
        w = way(SAND, 5)
        p = CLEAN.with_tiles(E.river_add(CLEAN, w))
        q = p.with_tiles(E.river_remove(p, [w[0], w[1]]))
        self.assertEqual((q.tiles[w[0]].rivers, q.tiles[w[0]].dist, sorted(q.tiles[w[1]].rivers)), ({}, 0, [w[2]]))
        self.assertEqual(Q.check(q), {})
        self.assertEqual(p.with_tiles(E.river_remove(p, [w[2]], whole=True)).tiles, CLEAN.tiles)

    def test_one_tile_loses_every_link_at_both_ends(self):
        w = way(SAND, 3)
        p = CLEAN.with_tiles(E.road_add(CLEAN, w))
        self.assertEqual(p.with_tiles(E.road_remove(p, [w[1]])).tiles, CLEAN.tiles)

    def test_a_way_never_crosses_the_sea_and_is_the_same_each_time(self):
        far = max(CLEAN.near(SHORE), key=lambda t: GEOM.arc_deg(t, WATER))
        other = max((t for t, s in CLEAN.tiles.items() if s.biome != P.SCALD and any(CLEAN.tiles[n].biome == P.SCALD for n in CLEAN.near(t))),
                    key=lambda t: GEOM.arc_deg(t, far))
        a = E.path(CLEAN, [far, other])
        self.assertFalse([t for t in a if CLEAN.tiles[t].biome == P.SCALD])
        self.assertEqual(a, E.path(CLEAN, [far, other]))

    def test_landmark_goes_with_the_mutators_it_rolled(self):
        p = touched(CLEAN, SAND, landmark=("Bay", "Old Bay", False), mutators=["Bay", "Junkyard"])
        got = E.landmark_remove(p, [SAND], {"Bay": ["Bay", "Fish"]})[SAND]
        self.assertEqual((got.landmark, got.mutators), (None, ["Junkyard"]))
        self.assertEqual(E.landmark_name(p, SAND, "New")[SAND].landmark, ("Bay", "New", False))


class FakeGame(object):
    """A game that keeps a planet in memory: enough to run an edit, an undo and a replay through the real commands."""

    def __init__(self, planet, folder, click=None):
        self.p, self.folder, self.click, self.redraws = planet, folder, click, 0

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    def dump(self, name):
        q = P.Planet({t: s.copy() for t, s in self.p.tiles.items()}, [dict(o) for o in self.p.places], [dict(r) for r in self.p.regions.values()], GEOM)
        q._nb = self.p._nb
        q.dry = self.p.dry
        return q

    def selected(self):
        return self.click

    def places(self):
        return self.p.places

    def regions(self):
        return list(self.p.regions.values())

    def tiles(self, ids):
        return {t: self.p.tiles[t].copy() for t in ids}

    def put(self, tiles):
        for t in tiles:
            self.p.tiles[t.id] = P.Tile.parse(t.line())

    def show_edit(self):
        self.redraws += 1

    def look(self, *a, **k):
        pass

    def dry_biomes(self, names):
        return sorted(set(names) & (P.SEAS | {"RUT_Umbra"}))

    def call(self, tool, **k):
        if tool == "jawa/world_objects_set":
            next(o for o in self.p.places if str(o["id"]) == k["ids"]).update({f: k[f] for f in ("tile", "faction", "name") if f in k})
        elif tool == "jawa/world_objects_add":
            self.p.places.append(dict(k, id=900 + len(self.p.places), isSettlement=True))
        elif tool == "jawa/world_objects_remove":
            self.p.places = [o for o in self.p.places if str(o["id"]) != k["ids"]]
        elif tool == "jawa/world_features_set":
            if k["action"] == "delete":
                del self.p.regions[k["featureId"]]
                return {}
            i = k.get("featureId", max(self.p.regions) + 1)
            r = self.p.regions.setdefault(i, dict(uniqueID=i, **{"def": k.get("def")}))
            r.update(name=k["name"], drawAngle=k["drawAngle"], maxDrawSizeInTiles=k["maxDrawSizeInTiles"])
            r["drawCenter"] = dict(zip("xyz", map(float, k["drawCenter"].split(",")))) if "drawCenter" in k else dict(zip("xyz", map(float, GEOM.vec[k["centerOnTile"]])))
            return {"featureId": i}
        return {}


class Sitting(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.old = (cli.LISTS, cli.session_file, cli.G.Game, cli.G.use_game, sys.stdout)
        cli.LISTS = self.dir
        cli.session_file = lambda: os.path.join(self.dir, "session.json")
        self.g = self.fresh(SAND)
        cli.G.Game = lambda *a, **k: self.g
        cli.G.use_game = lambda name: None      # the game is a fake: on Guardian the default ArchBig is no game of the machine
        self.path = os.path.join(self.dir, "s.jsonl")
        R.Record(self.path).begin(sitting="s", base="SAVE", base_sha256="0", tiles=GEOM.n, at="t")
        cli.session(sitting="s", list="s.jsonl")
        sys.stdout = open(os.devnull, "w")

    def tearDown(self):
        sys.stdout.close()
        cli.LISTS, cli.session_file, cli.G.Game, cli.G.use_game, sys.stdout = self.old

    def fresh(self, click=None):
        g = FakeGame(clean(), self.dir, click)
        for r in g.p.regions.values():
            r.update(drawCenter=dict(x=1.0, y=0.0, z=0.0), drawAngle=0.0, maxDrawSizeInTiles=9.0)
        return g

    def do(self, *words, said="so"):
        return cli.do_edit(self.g, list(words), said)

    def state(self):
        return {t: s.line() for t, s in self.g.p.tiles.items()}, [R.place_row(o) for o in self.g.p.places], {
            i: (r["name"], r["maxDrawSizeInTiles"], r["drawCenter"], r["drawAngle"]) for i, r in self.g.p.regions.items()}

    def edits(self):
        w = way(SAND, 4)
        home = self.g.p.places[0]["tile"]
        return [("biome", "here+1", "Umbra"), ("river", "add", ",".join(map(str, w))), ("river", "turn", str(w[0])), ("road", "add", "%d,%d" % (w[0], w[1])),
                ("hills", str(w[1]), "mountains"), ("place", "move", str(home), str(w[3])), ("place", "add", str(home), "Pirate", "New", "Home"),
                ("region", "new", "%d+1" % w[2], "Blue", "Field"), ("region", "name", str(w[2]), "Green", "Field"), ("place", "remove", str(home))]

    def test_each_edit_shows_and_keeps_the_words(self):
        for i, e in enumerate(self.edits(), 1):
            row = self.do(*e, said="word %d" % i)
            self.assertEqual((row["n"], row["said"], self.g.redraws), (i, "word %d" % i, i))
        self.assertEqual(len(R.Record(self.path).edits), len(self.edits()))

    def test_undo_all_gives_the_first_planet_back(self):
        first = self.state()
        for e in self.edits():
            self.do(*e)
        for _ in self.edits():
            self.assertEqual(cli.main(["undo"]), 0)
        self.assertEqual(self.state(), first)
        self.assertIsNone(R.Record(self.path).last_live())

    def test_a_stop_of_the_tour_is_done_and_taken_back_with_one_word(self):
        was, cli.TOUR = cli.TOUR, os.path.join(self.dir, "tour.json")
        self.addCleanup(setattr, cli, "TOUR", was)
        with open(cli.TOUR, "w", encoding="utf-8") as fh:
            json.dump({"stops": [dict(id="two-things", title="t", tile=SAND, wrong="w", pick="p", do=[["biome", str(SAND), "Umbra"], ["hills", str(SAND), "4"]])]}, fh)
        self.do("rain", "3", "5")
        first = self.state()
        self.assertEqual(cli.main(["take", "two-things", "--said", "yes"]), 0)
        self.assertNotEqual(self.state(), first)
        self.assertEqual(R.Record(self.path).live_of("two-things"), [3, 2])
        self.assertEqual(cli.main(["undo", "two-things"]), 0)
        self.assertEqual(self.state(), first)
        self.assertEqual(cli.main(["undo", "two-things"]), 2)

    def test_undo_under_a_later_edit_is_refused_and_names_it(self):
        self.do("biome", "here", "Umbra")
        self.do("biome", "here", "Webwork")
        before = self.state()
        with self.assertRaisesRegex(E.Refused, "edit 2"):
            cli.do_edit(self.g, [], "", undo=1)
        self.assertEqual(self.state(), before)

    def test_undo_refuses_a_later_region_rename_and_keeps_a_later_resize(self):
        self.do("region", "name", "here", "Blue")
        self.do("region", "name", "here", "Green")
        before = self.g.regions()[0].copy()
        with self.assertRaisesRegex(E.Refused, "edit 2"):
            cli.do_edit(self.g, [], "", undo=1)
        self.assertEqual(self.g.regions()[0], before)
        self.assertEqual(cli.main(["undo", "2"]), 0)
        self.do("region", "size", "here", "12")
        self.assertEqual(cli.main(["undo", "1"]), 0)
        self.assertEqual((self.g.regions()[0]["name"], self.g.regions()[0]["maxDrawSizeInTiles"]), ("Sand", 12))

    def test_undo_of_an_undo_restores_the_original_edit(self):
        self.do("hills", "here", "4")
        self.assertEqual(cli.main(["undo", "1"]), 0)
        self.assertEqual(cli.main(["undo", "2"]), 0)
        self.assertEqual(self.g.p.tiles[SAND].hills, 4)
        self.assertEqual(R.Record(self.path).last_live(), 1)
        self.assertEqual(cli.main(["undo"]), 0)
        self.assertEqual(self.g.p.tiles[SAND].hills, 1)

    def test_undo_keeps_a_later_edit_of_another_field(self):
        first = self.g.p.tiles[SAND].copy()
        self.do("biome", "here", "Umbra")
        self.do("hills", "here", "4")
        self.assertEqual(cli.main(["undo", "1"]), 0)
        self.assertEqual((self.g.p.tiles[SAND].biome, self.g.p.tiles[SAND].hills), (first.biome, 4))
        self.assertEqual(cli.main(["undo", "2"]), 0)
        self.assertEqual(self.g.p.tiles[SAND], first)

    def test_replay_on_a_fresh_copy_gives_the_same_planet(self):
        for e in self.edits():
            self.do(*e)
        cli.main(["undo"])
        want = self.state()
        self.g = self.fresh()
        self.assertEqual(cli.main(["replay", self.path]), 0)
        self.assertEqual(self.state()[0], want[0])
        self.assertEqual(sorted(map(str, self.state()[1])), sorted(map(str, want[1])))
        self.assertEqual(self.state()[2], want[2])

    def test_a_sitting_goes_on_after_the_game_was_closed(self):
        for e in self.edits():
            self.do(*e)
        want = self.state()
        self.g = self.fresh(SAND)
        was = cli.load_copy, cli.sha
        cli.load_copy, cli.sha = (lambda g, base, name: "x"), (lambda path: "0")
        try:
            self.assertEqual(cli.main(["resume", "s"]), 0)
        finally:
            cli.load_copy, cli.sha = was
        self.assertEqual(self.state()[0], want[0])
        self.do("biome", "here", "Webwork")
        for _ in range(len(self.edits()) + 1):
            self.assertEqual(cli.main(["undo"]), 0)
        self.assertEqual(self.state()[0], {t: s.line() for t, s in self.fresh().p.tiles.items()})

    def test_replay_on_other_ground_writes_nothing(self):
        first, second = way(SAND, 2)
        self.do("hills", str(first), "4")
        self.do("hills", str(second), "4")
        self.g = self.fresh()
        self.g.p.tiles[second].heat += 1.0
        before = self.state()
        with patch.object(self.g, "put", wraps=self.g.put) as put:
            self.assertEqual(cli.main(["replay", self.path]), 2)
        self.assertEqual(self.state(), before)
        put.assert_not_called()

    def test_a_change_from_outside_is_named_and_can_go_on_the_list(self):
        self.do("biome", "here", "Umbra")
        self.g.p.tiles[3].hills = 4
        with self.assertRaisesRegex(E.Refused, "adopt"):
            self.do("biome", "here", "Webwork")
        self.assertEqual(cli.main(["adopt"]), 0)
        self.assertEqual(list(R.Record(self.path).edits[-1]["tiles"]), ["3"])
        self.do("biome", "here", "Webwork")

    def test_nothing_selected_writes_nothing(self):
        self.g.click = None
        before = self.state()
        self.assertEqual(cli.main(["biome", "here", "Umbra"]), 2)
        self.assertEqual(self.state(), before)
        self.assertEqual(R.Record(self.path).edits, [])

    def test_a_negative_number_is_a_value(self):
        self.assertEqual(cli.main(["height", "here", "-20", "--said", "lower"]), 0)
        self.assertEqual(self.g.p.tiles[SAND].elev, 80)


class Tour(unittest.TestCase):
    def check_command(self, words):
        """A command of a stop is a kind of edit and, where the kind has actions, an action that cli.py accepts."""
        self.assertTrue(all(isinstance(w, str) for w in words), words)
        self.assertIn(words[0], cli.EDITS)
        if words[0] in cli.VERBS:
            self.assertIn(words[1], cli.VERBS[words[0]], words)

    def test_a_misspelled_action_is_not_a_command(self):
        for kind in ("river", "road", "mutator", "landmark", "place", "region"):
            with self.assertRaises(AssertionError, msg=kind):
                self.check_command([kind, "trun", "5"])

    def test_each_stop_can_be_shown_and_done(self):
        with open(cli.TOUR, encoding="utf-8") as fh:
            ss = json.load(fh)["stops"]
        self.assertEqual(len({s["id"] for s in ss}), len(ss))
        for s in ss:
            for k in ("id", "title", "tile", "wrong", "pick"):
                self.assertTrue(s.get(k) not in (None, ""), (s["id"], k))
            self.assertIn(s["tile"], CLEAN.tiles)
            for tile, what in s.get("places", []):
                self.assertTrue(tile in CLEAN.tiles and what, s["id"])
            for words in s.get("do", []):
                self.check_command(words)
                if words[0] == "paint":
                    self.assertTrue(os.path.exists(os.path.join(cli.REPO, words[1])), words[1])

    def test_the_page_says_the_tour_of_today(self):
        with open(os.path.join(os.path.dirname(cli.TOUR), "TOUR.md"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), cli.tour_page(cli.stops()), "run: ./maptable tour --page")


class BridgeReads(unittest.TestCase):
    def test_large_tile_read_respects_inline_limit(self):
        g = cli.G.Game(folder="unused")
        def call(tool, *, tiles):
            self.assertEqual(tool, "jawa/world_state_get")
            ids = list(map(int, tiles.split(",")))
            if len(ids) > 2000:
                raise cli.G.GameSays("More than 2000 tiles: give path")
            return {"lines": [CLEAN.tiles[t].line() for t in ids]}
        with patch.object(g, "call", side_effect=call):
            self.assertEqual(list(g.tiles(range(2001))), list(range(2001)))


class TheSave(unittest.TestCase):
    def test_a_copy_is_loaded_and_the_base_stays_as_it_was(self):
        import game_paths
        with tempfile.TemporaryDirectory() as d:
            base, copy = os.path.join(d, "BASE.rws"), os.path.join(d, "one.rws")
            with open(base, "w", encoding="utf-8") as fh:
                fh.write("the planet")
            calls = []

            class Loads(FakeGame):
                def to_menu(self):
                    calls.append("menu")

                def call(self, tool, **k):
                    calls.append(k.get("saveName"))

            was, game_paths.SAVES = game_paths.SAVES, d
            try:
                g = Loads(CLEAN, d)
                cli.load_copy(g, "BASE", "one")
                self.assertEqual(calls, ["menu", "one"])
                with open(copy, "w", encoding="utf-8") as fh:
                    fh.write("a sitting")
                for name in ("one", "BASE"):
                    with self.assertRaisesRegex(E.Refused, "never written over"):
                        cli.load_copy(g, "BASE", name)
                with self.assertRaisesRegex(E.Refused, "no save"):
                    cli.load_copy(g, "NOT_THERE", "two")
            finally:
                game_paths.SAVES = was
            with open(base, encoding="utf-8") as fh:
                self.assertEqual(fh.read(), "the planet")
            with open(copy, encoding="utf-8") as fh:
                self.assertEqual(fh.read(), "a sitting")

    def test_an_area_of_an_absent_mod_is_left_out_of_the_copy(self):
        import game_paths
        home, road = '<li Class="Area_Home"><ID>0</ID></li>', '<li Class="Vehicles.Area_Road"><ID>6</ID></li>'
        whole = "<savegame><areaManager><areas>%s%s</areas></areaManager></savegame>" % (home, road)
        for has, want, named in ((lambda n: n == "Area_Home", whole.replace(road, ""), True), (lambda n: True, whole, False)):
            with tempfile.TemporaryDirectory() as d:
                with open(os.path.join(d, "BASE.rws"), "w", encoding="utf-8") as fh:
                    fh.write(whole)
                g = FakeGame(CLEAN, d)
                g.has_type, g.to_menu, g.call = has, (lambda: None), (lambda tool, **k: None)
                out = io.StringIO()
                with patch.object(game_paths, "SAVES", d), contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                    cli.load_copy(g, "BASE", "one")
                self.assertEqual("Vehicles.Area_Road" in out.getvalue(), named, out.getvalue())
                for name, text in (("one", want), ("BASE", whole)):
                    with open(os.path.join(d, name + ".rws"), encoding="utf-8") as fh:
                        self.assertEqual(fh.read(), text)

    def test_the_game_says_which_classes_it_has(self):
        g = cli.G.Game.__new__(cli.G.Game)
        has = {"Area_Home": "RimWorld.Area_Home", "Vehicles.Area_Road": "Vehicles.Area_Road"}
        with patch.object(g, "call", side_effect=lambda tool, **k: {"result": has.get(k["args"].split("|")[0], "null")}, create=True):
            self.assertEqual([g.has_type(n) for n in ("Area_Home", "Vehicles.Area_Road", "Dubs.Area_X")], [True, True, False])
            has.clear()
            with self.assertRaises(cli.G.GameSays):
                g.has_type("Vehicles.Area_Road")


# ---- the promises of design/specs/2026-12-28-map-table/boundary.md, each by its name ----------------------------------
RAN = set()


def holds(case, *names):
    """Run these tests of a class; a fault in one is a fault of the promise."""
    RAN.update((case, n) for n in names)
    got = unittest.TextTestRunner(stream=sys.stderr, verbosity=0).run(unittest.TestSuite(case(n) for n in names))
    assert got.testsRun == len(names) and got.wasSuccessful() and not got.skipped, names


def t_an_edit_shows_at_once_and_keeps_his_words():
    holds(Sitting, "test_each_edit_shows_and_keeps_the_words", "test_a_negative_number_is_a_value")


def t_undo_gives_the_first_planet_back():
    holds(Sitting, "test_undo_all_gives_the_first_planet_back")


def t_undo_never_eats_a_later_edit():
    holds(Sitting, "test_undo_under_a_later_edit_is_refused_and_names_it", "test_undo_keeps_a_later_edit_of_another_field")


def t_one_word_does_a_stop_and_one_word_takes_it_back():
    holds(Sitting, "test_a_stop_of_the_tour_is_done_and_taken_back_with_one_word")


def t_the_list_gives_the_same_planet_again():
    holds(Sitting, "test_replay_on_a_fresh_copy_gives_the_same_planet")


def t_a_sitting_goes_on_after_the_game_closed():
    holds(Sitting, "test_a_sitting_goes_on_after_the_game_was_closed")


def t_other_ground_is_refused_whole():
    holds(Sitting, "test_replay_on_other_ground_writes_nothing")


def t_a_change_from_outside_is_named():
    holds(Sitting, "test_a_change_from_outside_is_named_and_can_go_on_the_list")


def t_no_click_no_write():
    holds(Sitting, "test_nothing_selected_writes_nothing")


def t_the_base_save_is_never_written():
    holds(TheSave, "test_a_copy_is_loaded_and_the_base_stays_as_it_was")


def t_the_copy_keeps_its_areas():
    holds(TheSave, "test_an_area_of_an_absent_mod_is_left_out_of_the_copy", "test_the_game_says_which_classes_it_has")


def t_a_broken_ruling_is_named_with_its_tile():
    holds(Rulings, "test_each_planted_fault_turns_its_ruling_red", "test_clean_planet_breaks_nothing", "test_right_things_stay_green",
          "test_wastes_with_no_radiation_at_all_is_one_fault", "test_night_rain_names_the_tile_that_got_rain")


def t_a_ruling_without_a_planted_fault_is_refused():
    holds(Rulings, "test_every_ruling_has_a_planted_fault")


def t_a_check_that_throws_is_not_a_pass():
    holds(Rulings, "test_a_check_that_throws_is_a_fault_not_a_pass")


def t_a_river_edit_leaves_a_river_that_flows():
    holds(Edits, "test_river_falls_from_source_to_mouth", "test_river_turns_round_and_back", "test_turn_gives_a_direction_to_a_flat_river",
          "test_turn_of_a_river_that_splits_and_joins_leaves_no_flat_step", "test_a_river_with_a_loop_or_an_old_flat_step_can_still_be_edited",
          "test_an_edit_that_makes_a_flat_step_is_refused", "test_side_river_joins_and_a_long_branch_lifts_the_river",
          "test_river_against_the_flow_is_refused", "test_river_remove_part_and_whole", "test_one_tile_loses_every_link_at_both_ends")


def t_the_river_of_the_globe_is_on_the_map():
    holds(Edits, "test_a_river_edit_keeps_the_marks_of_the_local_maps_right", "test_mend_gives_a_river_its_mark_and_takes_a_stray_one",
          "test_a_mark_in_a_biome_that_shows_no_river_is_a_fault_and_goes")


def t_the_heat_follows_the_height():
    holds(Edits, "test_height_takes_the_heat_with_it")


def t_each_stop_can_be_shown_and_done():
    holds(Tour, "test_each_stop_can_be_shown_and_done", "test_a_misspelled_action_is_not_a_command")


def t_the_tour_page_says_the_tour_of_today():
    holds(Tour, "test_the_page_says_the_tour_of_today")


def passes(module):
    """A promise whose tests stand in a file of their own: that file's main() has to pass."""
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        failed = __import__(module).main()
    assert not failed, "; ".join(l for l in said.getvalue().splitlines() if l.startswith("FAIL"))


def t_every_mark_is_true_of_its_tile():
    passes("selftest_needs")


def t_the_planet_is_carried_and_all_else_stays():
    passes("selftest_carry")


def t_a_list_is_written_without_a_game_or_refused():
    passes("selftest_offline")


def main():
    bad = 0
    for t in (t_an_edit_shows_at_once_and_keeps_his_words, t_undo_gives_the_first_planet_back, t_undo_never_eats_a_later_edit,
              t_one_word_does_a_stop_and_one_word_takes_it_back, t_the_list_gives_the_same_planet_again,
              t_a_sitting_goes_on_after_the_game_closed, t_other_ground_is_refused_whole, t_a_change_from_outside_is_named,
              t_no_click_no_write, t_the_base_save_is_never_written, t_the_copy_keeps_its_areas, t_a_broken_ruling_is_named_with_its_tile,
              t_a_ruling_without_a_planted_fault_is_refused, t_a_check_that_throws_is_not_a_pass, t_a_river_edit_leaves_a_river_that_flows,
              t_the_river_of_the_globe_is_on_the_map, t_the_heat_follows_the_height, t_each_stop_can_be_shown_and_done,
              t_the_tour_page_says_the_tour_of_today, t_every_mark_is_true_of_its_tile, t_the_planet_is_carried_and_all_else_stays,
              t_a_list_is_written_without_a_game_or_refused):
        try:
            t()
            print("ok   %s" % t.__name__)
        except AssertionError as e:
            bad += 1
            print("FAIL %s: %s" % (t.__name__, e))
    rest = 0
    for case in (Rulings, Words, Edits, Sitting, Tour, BridgeReads, TheSave):
        for n in unittest.TestLoader().getTestCaseNames(case):
            if (case, n) not in RAN:
                rest += 1
                try:
                    holds(case, n)
                except AssertionError as e:
                    bad += 1
                    print("FAIL %s" % e)
    print("%s: 21 promises and %d other tests" % ("%d FAILED" % bad if bad else "all passed", rest))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
