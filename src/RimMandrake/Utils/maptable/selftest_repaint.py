#!/usr/bin/env python3
"""Selftest of the repaint of the planet by the rules, offline: the list in git, held on the planet that it was made for, and the
stages on planted faults. No game.
Run: python3 src/RimMandrake/Utils/maptable/selftest_repaint.py"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import planet as P                                                                                                 # noqa: E402
import promises as Q                                                                                               # noqa: E402
import record as R                                                                                                 # noqa: E402
import repaint as X                                                                                                # noqa: E402
import worldrules as W                                                                                             # noqa: E402

LISTS = os.path.join(W.REPO, "world", "map_table")
LIST = os.path.join(LISTS, "rules_repaint_2.jsonl")
NOW = P.read_dump(os.path.join(LISTS, "planet_dec29b"))
AFTER = X.after(NOW, LIST)
RULES = W.load()["rules"]


def changed(p, t, **kw):
    s = p.tiles[t].copy()
    for k, v in kw.items():
        setattr(s, k, v)
    return p.with_tiles({t: s})


def t_the_list_keeps_every_rule():
    """No tile breaks a rule after the list, and no ruling has a tile that it did not have before."""
    left = {k: v[:3] for k, v in W.broken(AFTER, RULES).items() if v}
    assert not left, "rules that the repaint still breaks: %s" % left
    before, after = Q.check(NOW), Q.check(AFTER)
    radiation = "radiation-is-of-the-wastes"
    old, new = before.pop(radiation, []), after.pop(radiation, [])
    # A new biome leaves old marks behind. stamp.py runs after the repaint and takes them away (selftest_stamp.py holds that).
    for q in (before, after):
        q.pop("every-mark-is-true-of-its-tile")
    made, _ = Q.difference(before, after)
    assert not made, "rulings that the repaint breaks: %s" % made[:3]

    # The absence of a mark anywhere in the Wastes is one planet-wide fault.
    # The checker reports it on the lowest Wastes tile, which can move.
    missing = "not one tile of the Wastes has the radiation mark"
    assert not any(why == missing for _, why in new) or any(why == missing for _, why in old), "the Wastes lost their last radiation mark"
    added = {t for t, why in new if why != missing} - {t for t, why in old if why != missing}
    assert not added, "new radiation marks off the Wastes on tiles %s" % sorted(added)


def t_a_tile_in_the_wrong_place_is_named():
    """Each planted fault is named by its rule, and the same tile is not named before."""
    dark = next(t for t in AFTER.tiles if AFTER.arc(t) > 120 and AFTER.tiles[t].biome == X.ICE)
    dusk = next(t for t in AFTER.tiles if 100 < AFTER.arc(t) < 104 and AFTER.tiles[t].biome == X.ABYSS)
    flat = next(t for t in AFTER.tiles if AFTER.tiles[t].biome == "RM_Stillsand" and AFTER.tiles[t].hills == 1 and AFTER.arc(t) < 40)
    seep = next(t for r in W.seeps(AFTER) for t in sorted(r) if AFTER.downstream(t)[0] and AFTER.tiles[t].elev <= 560)
    lee = next(t for t in AFTER.tiles if AFTER.region_name(t) == "Ashfall Range" and AFTER.tiles[t].hills == 4)
    for rule, t, biome in (("contagion-only-on-mountains", flat, W.CONTAGION), ("contagion-only-in-the-wet-wind", lee, W.CONTAGION),
                           ("abyss-near-the-terminator", dark, X.ABYSS), ("cauldron-near-the-edge-of-night", dusk, "RM_Cauldron"),
                           ("no-wastes-in-the-dark", dark, X.WASTES), ("cracked-lands-can-flood", flat, X.CANYON),
                           ("seep-runs-through-miasma", seep, "RM_LeaningScrub"), ("seep-mouth-is-miasma", 3222, "RM_LeaningScrub"),
                           ("one-summit-drinks-at-the-hot-point", X.PEAK, "RM_Webwork")):
        r = [r for r in RULES if r["id"] == rule]
        assert t in W.broken(changed(AFTER, t, biome=biome), r)[rule], "%s does not name tile %d as %s" % (rule, t, biome)
        assert t not in W.broken(AFTER, r)[rule], "%s names tile %d on the good planet" % (rule, t)


def t_no_high_jungle_under_a_low_sun():
    """Past 60 degrees from the point under the sun stands no Greentide, Webwork or Fever Wood, and each one planted there is named. The
    Contagion there is no fault."""
    r = [r for r in RULES if r["id"] == "no-high-jungle-under-a-low-sun"]
    rule = r[0]["id"]
    low = [t for t, s in AFTER.tiles.items() if AFTER.arc(t) > X.LOW_SUN and s.biome not in P.SEAS]
    assert W.broken(NOW, r)[rule] == [] and W.broken(AFTER, r)[rule] == []
    # The page's 60 degrees, not X.LOW_SUN: the constant and the rule can drift together.
    high = [t for t, s in AFTER.tiles.items() if AFTER.arc(t) > 60 and s.biome in ("RM_Greentide", "RM_Webwork", "RM_FeverWood")]
    assert not high, "high jungle more than 60 degrees from the point under the sun on tiles %s" % sorted(high)[:6]
    for biome in ("RM_Greentide", "RM_Webwork", "RM_FeverWood"):
        assert W.broken(changed(AFTER, low[0], biome=biome), r)[rule] == [low[0]], "a planted %s is not named" % biome
    assert any(AFTER.tiles[t].biome == W.CONTAGION for t in low), "the Dew Horn is no longer red"
    river = [t for t in low if AFTER.tiles[t].rivers and AFTER.tiles[t].hills < 4]
    coat = [r for r in RULES if r["id"] == "river-is-coated-in-jungle"]
    assert river and not W.broken(AFTER, coat)[coat[0]["id"]], "a rule asks for jungle at a river under the low sun"


def t_a_seep_begins_low_and_needs_no_rain():
    """The three rivers of the Grey Sea begin in the foothills at 500 m or lower and run through the Miasma to the sea; one that is led
    back up to its old peak is named. The Ore Moot and The Claim Jump keep their river."""
    rule = [r for r in RULES if r["id"] == "seep-begins-low"]
    seeps = W.seeps(AFTER)
    assert len(seeps) == 3, "rivers of the Grey Sea: %d" % len(seeps)
    for r in seeps:
        head = max(r, key=lambda t: AFTER.tiles[t].dist)
        s = AFTER.tiles[head]
        assert s.elev <= 500 and s.hills < 4 and "Headwater" in s.mutators, "the seep of tile %d: %s" % (head, s.line())
        assert all(AFTER.tiles[t].biome == "RM_Miasma" for t in r), "a seep that leaves the Miasma: %s" % sorted(r)
        up = next(n for n in AFTER.near(head) if AFTER.tiles[n].elev > X.SEEP_M and not AFTER.tiles[n].rivers and AFTER.tiles[n].biome not in P.SEAS)
        led = AFTER.with_tiles(X.E.river_add(AFTER, [up, head], "Creek"))
        assert W.broken(led, rule)["seep-begins-low"] == [up], "a seep from %d m is not named" % AFTER.tiles[up].elev
    for name in ("The Ore Moot", "The Claim Jump"):
        t = next(t for t, o in X.towns(AFTER).items() if o["name"] == name)
        assert AFTER.tiles[t].rivers, "%s has lost its river" % name


def t_one_mountain_is_the_tallest():
    """The river of Warthorn begins on a mountain twice as tall as any other, red on its top, that a person can climb; another mountain as
    tall is named, and so is this one when it is made low again."""
    top, rule = AFTER.tiles[X.PEAK], [r for r in RULES if r["id"] == "one-mountain-is-the-tallest"]
    rest = max(s.elev for t, s in AFTER.tiles.items() if t != X.PEAK)
    assert X.PEAK == 16640 and top.elev == 5000 and rest < 3000, "the river begins on tile %d at %d m, the next tile stands at %d m" % (X.PEAK, top.elev, rest)
    assert top.elev >= 1.9 * rest and top.hills == 4 and top.biome == W.CONTAGION, "the mountain is %d m, the next %d m, hills %d" % (top.elev, rest, top.hills)
    assert AFTER.downstream(X.PEAK) == ([], [X.WARTHORN]) and AFTER.downstream(X.WARTHORN)[1] == [8036], "the river does not run by Warthorn"
    assert AFTER.tiles[X.WARTHORN].biome == NOW.tiles[X.WARTHORN].biome == "RM_Greentide", "the jungle of Warthorn is gone"
    named = {t for t in AFTER.tiles if AFTER.region_name(t) == "Cloudthief"}
    assert named == {X.PEAK} | set(AFTER.near(X.PEAK)) - {X.WARTHORN}, "the name of the mountain lies on %s" % sorted(named)
    assert AFTER.region_name(X.WARTHORN) == NOW.region_name(X.WARTHORN), "Warthorn is now of the region %s" % AFTER.region_name(X.WARTHORN)
    assert all(AFTER.region_name(t) for t in AFTER.tiles if NOW.region_name(t)), "a tile lost its region"
    assert W.broken(changed(AFTER, 7405, elev=4000.0), rule)[rule[0]["id"]] == [7405]
    assert W.broken(changed(AFTER, X.PEAK, elev=1038.0), rule)[rule[0]["id"]] == [X.PEAK]
    dry = [r for r in RULES if r["id"] == "contagion-only-in-the-wet-wind"]
    assert W.broken(changed(AFTER, X.PEAK, elev=2500.0), dry)[dry[0]["id"]] == [X.PEAK], "a lower mountain there may be red too"


def t_the_rim_is_whole_but_for_the_gaps():
    """Nobody walks from the Scald to the land outside over ground lower than a mountain, except along a boiling river."""
    def ways_out(p, shut):
        far = W.steps(p, [t for t, s in p.tiles.items() if s.biome == P.SCALD])
        todo = [t for t in p.tiles if far[t] == 1 and p.tiles[t].hills < 4 and t not in shut]
        seen = set(todo)
        while todo:
            t = todo.pop()
            if far[t] >= W.NEAR_RING:
                return t
            for n in p.near(t):
                if n not in seen and n not in shut and p.tiles[n].hills < 4 and p.tiles[n].biome != P.SCALD:
                    seen.add(n)
                    todo.append(n)
        return None
    gaps = {t for way in X.boiling(AFTER).values() for t in way}
    assert len(X.boiling(AFTER)) == 4, "boiling rivers: %s" % sorted(X.boiling(AFTER))
    assert ways_out(NOW, gaps) is not None, "the rim of today reads as whole, so this test cannot fail"
    out = ways_out(AFTER, gaps)
    assert out is None, "a way out of the crater reaches tile %s with no mountain in it" % out


def t_a_river_is_red_only_at_its_spring():
    """A river that has left the Contagion never enters it again, and a river out of the Scald never touches it."""
    clear = set()
    for t in sorted((t for t, s in AFTER.tiles.items() if s.rivers), key=lambda t: -AFTER.tiles[t].dist):
        s, up = AFTER.tiles[t], AFTER.downstream(t)[0]
        if any(n in clear for n in up) or s.biome != W.CONTAGION:
            assert s.biome != W.CONTAGION, "the river is red again on tile %d" % t
            clear.add(t)
    oozing = set().union(*W.seeps(AFTER))
    heads = [t for t, s in AFTER.tiles.items() if s.rivers and not AFTER.downstream(t)[0] and s.biome != P.SCALD and t not in oozing]
    bad = [t for t in heads if not X.is_spring(AFTER, t)]
    assert heads and not bad, "rivers that begin on no mountain with rain: %s" % bad
    # Said here again, not only by X.is_spring: the stages place the springs by it, so a wrong one would agree with itself.
    off = [t for t in heads if AFTER.tiles[t].biome != W.CONTAGION or AFTER.tiles[t].hills < 4]
    assert not off, "rivers that begin off the mountains of the Contagion: %s" % off


def t_a_river_is_thin_at_its_spring_and_dies_in_a_pan():
    """The first link of every rain river is a creek, a wide one planted there is made thin, and no river dies in one lone tile of salt."""
    heads = [t for t, s in AFTER.tiles.items() if s.rivers and not AFTER.downstream(t)[0] and s.biome != P.SCALD]
    wide = [t for t in heads if AFTER.tiles[t].rivers[AFTER.downstream(t)[1][0]] != "Creek"]
    assert heads and not wide, "rivers that are wide at the spring: %s" % wide
    head = heads[0]
    down = AFTER.downstream(head)[1][0]
    fat = {a: dict(AFTER.tiles[a].rivers) for a in (head, down)}
    fat[head][down] = fat[down][head] = "HugeRiver"
    planted = changed(changed(AFTER, head, rivers=fat[head]), down, rivers=fat[down])
    assert X.thin_at_the_top(planted, NOW).tiles[head].rivers[down] == "Creek", "a wide spring stays wide"
    m = W.measures(AFTER)
    lone = [t for t, s in AFTER.tiles.items() if s.rivers and s.biome == X.WASTES and not AFTER.downstream(t)[1] and m[t]["patch"] < 2]
    assert not lone, "rivers that die in one white tile: %s" % lone


def t_water_runs_down():
    """The stage mends a river that climbs, and moves the heat with the height; the list leaves no step that climbs, and every stage
    that moves a height moves the heat with it."""
    way = next(w for w in X.boiling(AFTER).values() if len(w) > 6)
    high = changed(AFTER, way[3], elev=AFTER.tiles[way[0]].elev + 900.0)
    assert X.uphill(high) > 0 and X.uphill(X.downhill(high)) == 0, "a river that climbs is not mended"
    s, m = high.tiles[way[3]], X.downhill(high).tiles[way[3]]
    assert abs((m.heat - s.heat) - (s.elev - m.elev) * 0.0055) < 0.11, "the heat did not follow the height: %s, %s" % (s.heat, m.heat)
    assert X.uphill(NOW) > 0 and X.uphill(AFTER) == 0, "steps that climb: %d, then %d" % (X.uphill(NOW), X.uphill(AFTER))
    # Read off the planet here, not by X.uphill: a repaint that cannot see a rise would agree with itself.
    # The one step left out goes from the Scald to the land: a boiling river pours out there, and a sea tile's height is its floor.
    climbs = [(t, n) for t, s in AFTER.tiles.items() if s.rivers and s.biome != P.SCALD
              for n in AFTER.downstream(t)[1] if AFTER.tiles[n].elev > s.elev]
    assert not climbs, "river steps that climb: %s" % climbs[:6]
    p = NOW
    for what, _, q in X.make(NOW):
        cold = [t for t, s in q.tiles.items() if s.elev != p.tiles[t].elev
                and abs((s.heat - p.tiles[t].heat) - (max(0.0, p.tiles[t].elev) - max(0.0, s.elev)) * 0.0055) >= 0.11]
        assert not cold, "the stage '%s' moves a height and not the heat on tiles %s" % (what, sorted(cold)[:6])
        p = q


def t_the_same_planet_gives_the_same_list():
    """All the stages, done again from the dump in git, are the edits of the list, tile for tile."""
    rec, p = R.Record(LIST), NOW
    assert len(rec.edits) == len(X.STAGES), "the list has %d edits and there are %d stages" % (len(rec.edits), len(X.STAGES))
    stages = list(X.make(NOW))
    assert len(stages) == len(rec.edits), "repaint ran %d stages but the list has %d edits" % (len(stages), len(rec.edits))
    for (what, _, q), e in zip(stages, rec.edits):
        want = {int(t): a for t, (_, a) in e["tiles"].items()}
        got = {t: s.line() for t, s in q.tiles.items() if s != p.tiles[t]}
        assert e["does"].endswith(what) and got == want, "the stage '%s' gives %d tiles and the list has %d" % (what, len(got), len(want))
        p = q


def t_no_long_ruler_along_the_night():
    """Along the edge of night the border of the Abyss toward the day does not follow one line of distance from the sun."""
    def spread(p):
        arcs = [p.arc(t) for t, s in p.tiles.items() if s.biome == X.ABYSS and p.arc(t) < 98
                and any(p.arc(n) < p.arc(t) and p.tiles[n].biome != X.ABYSS and p.tiles[n].biome not in P.SEAS for n in p.near(t))]
        most = max(sum(1 for a in arcs if x <= a < x + 1.0) for x in arcs)
        return most / float(len(arcs))
    ruler = NOW.with_tiles({t: changed(NOW, t, biome=X.ABYSS if 90 <= NOW.arc(t) < 98 else X.ROT).tiles[t]
                            for t, s in NOW.tiles.items() if 80 < NOW.arc(t) < 98 and s.biome not in P.SEAS})
    assert spread(ruler) > 0.6, "a border drawn with a ruler reads as natural: %.2f" % spread(ruler)
    assert spread(AFTER) < 0.4, "the border of the Abyss keeps to one line: %.2f of it" % spread(AFTER)


def t_his_own_places_stay():
    """The seas, the Umbra, the Forge, Warthorn, Bitterleaf, the oasis of Gorga and the crater of the Kiln keep their ground."""
    for t, s in NOW.tiles.items():
        if t in X.KEEP or t in X.KILN or s.biome in P.SEAS or s.biome in ("RUT_Umbra", W.FORGE):
            assert AFTER.tiles[t].biome == s.biome, "tile %d was %s and is %s" % (t, s.biome, AFTER.tiles[t].biome)
    # Named here by tile, not by X.KEEP and X.KILN: a place dropped from those would be repainted and agree with itself.
    his = {"Warthorn": 16641, "the oasis of Gorga": 3638, "Bitterleaf": 6645}
    his.update(("the crater of the Kiln, tile %d" % t, t) for t in (650, 6323, 11181, 11182, 11183))
    lost = {name: (NOW.tiles[t].biome, AFTER.tiles[t].biome) for name, t in his.items() if AFTER.tiles[t].biome != NOW.tiles[t].biome}
    assert not lost, "his places were repainted: %s" % lost
    towns = X.towns(NOW)
    shut = [t for t in towns if AFTER.tiles[t].hills == 5]
    assert towns and not shut, "towns on ground that nobody can enter: %s" % shut
    cut = [t for t, s in AFTER.tiles.items() if s.roads and s.hills == 5]
    assert not cut, "roads over ground that nobody can enter: %s" % cut


def t_the_drawn_map_shows_what_changed():
    """The drawn map of the planet after differs from the map of today, and the same planet gives the same picture."""
    import flatmap as F
    with tempfile.TemporaryDirectory() as d:
        shots = []
        for name, p in (("now", NOW), ("after", AFTER), ("again", AFTER)):
            F.discs(p, os.path.join(d, name + ".png"), 200)
            with open(os.path.join(d, name + ".png"), "rb") as fh:
                shots.append(fh.read())
    assert shots[0] != shots[1] and shots[1] == shots[2], "the drawn map does not follow the planet"
    check_draw_order()
    check_draw_creates_its_output_folder()


def check_draw_order():
    import flatmap as F

    reordered = NOW.with_tiles({})
    reordered.tiles = dict(reversed(tuple(NOW.tiles.items())))
    with tempfile.TemporaryDirectory() as d:
        shots = []
        for name, planet in (("original", NOW), ("reordered", reordered)):
            path = os.path.join(d, name + ".png")
            F.discs(planet, path, 200)
            with open(path, "rb") as fh:
                shots.append(fh.read())
    assert shots[0] == shots[1], "tile order changes the drawn map"


def t_a_region_that_goes_is_gone():
    """The stamp of the names takes each old region off the planet and brings its own."""
    stamp = os.path.join(LISTS, "names_on_real_planet.jsonl")
    before = P.read_dump(os.path.join(LISTS, "planet_real_2026-12-31"))
    old = set(before.regions)
    p = X.after(before, stamp)
    want = {b["uniqueID"] for _, b in R.Record(stamp).fold()[2] if b}
    assert old and set(p.regions) == want and not old & want, "%d regions stay that the list takes off" % len(set(p.regions) & old)
    assert set(before.regions) == old, "the planet that was read is changed"


def check_draw_creates_its_output_folder():
    with tempfile.TemporaryDirectory() as d:
        folder = os.path.join(d, "pictures")
        assert X.main(["draw", os.path.join(LISTS, "planet_dec29b"), LIST, folder]) == 0
        assert set(os.listdir(folder)) == {"now.png", "after.png"}


def main():
    tests = (t_the_list_keeps_every_rule, t_a_tile_in_the_wrong_place_is_named, t_no_high_jungle_under_a_low_sun,
             t_a_seep_begins_low_and_needs_no_rain, t_one_mountain_is_the_tallest, t_the_rim_is_whole_but_for_the_gaps,
             t_a_river_is_red_only_at_its_spring, t_a_river_is_thin_at_its_spring_and_dies_in_a_pan, t_water_runs_down,
             t_the_same_planet_gives_the_same_list, t_his_own_places_stay, t_no_long_ruler_along_the_night, t_the_drawn_map_shows_what_changed,
             t_a_region_that_goes_is_gone)
    bad = 0
    for t in tests:
        try:
            t()
            print("ok   %s" % t.__name__)
        except AssertionError as e:
            bad += 1
            print("FAIL %s: %s" % (t.__name__, e))
    print("%s: %d promises" % ("%d FAILED" % bad if bad else "all passed", len(tests)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
