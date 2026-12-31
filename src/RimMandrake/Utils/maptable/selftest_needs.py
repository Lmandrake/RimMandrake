#!/usr/bin/env python3
"""Selftest of needs.py, offline: a mark that is not true of its tile is named, and the mend takes it off. No game.
Run: python3 src/RimMandrake/Utils/maptable/selftest_needs.py"""
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import needs as N                    # noqa: E402
import planet as P                   # noqa: E402
import repaint as X                  # noqa: E402
import selftest_maptable as M        # noqa: E402

LISTS = os.path.join(N.REPO, "world", "map_table")
SAND, SHORE, WATER, CLEAN = M.SAND, M.SHORE, M.WATER, M.CLEAN
COLD = M.near_arc(CLEAN, 130)
FAR = next(t for t in sorted(CLEAN.tiles) if CLEAN.tiles[t].biome == P.SCALD and all(CLEAN.tiles[n].biome == P.SCALD for n in CLEAN.ring(t, 1)))


def names(p, t, keep=()):
    return {k for _, k, _ in N.untrue(N.Ground(p), t, keep=keep)}


# what he saw, and one planted case for each column of the table: (the tile, what stands on it, the kinds that must be named)
FALSE = {
    "ice dunes in a hot sea": (WATER, dict(mutators=["IceDunes"], landmark=("IceDunes", "Carys's Undoing Ice Dunes", False)), {"IceDunes"}),
    "a gravel beach in the open sea": (FAR, dict(mutators=["VEE_GravelBeach"], landmark=("VEE_GravelBeach", "Laroler Gravel Shore", False)), {"VEE_GravelBeach"}),
    "an island in the land": (SHORE, dict(landmark=("CoastalIsland", "Core Island", False)), {"CoastalIsland"}),
    "a thing of the land in a sea": (WATER, dict(mutators=["Caves"]), {"Caves"}),
    "a thing of the sea on the land": (SAND, dict(mutators=["VEE_MarineSanctuary"]), {"VEE_MarineSanctuary"}),
    "biomes": (SAND, dict(mutators=["VEE_Mycelium"]), {"VEE_Mycelium"}),
    "hills, too low": (SAND, dict(mutators=["Mountain", "Caves"]), {"Mountain", "Caves"}),
    "hills, too high": (SAND, dict(hills=3, mutators=["Dunes"]), {"Dunes"}),
    "heat": (COLD, dict(biome="RM_TheRot", mutators=["Muddy"]), {"Muddy"}),
    "sea beside": (SAND, dict(mutators=["RM_SeaCoast"]), {"RM_SeaCoast"}),
    "sea none": (SHORE, dict(mutators=["DryLake"]), {"DryLake"}),
    "river yes": (SAND, dict(biome="RM_Miasma", mutators=["VEE_FloodPlains"]), {"VEE_FloodPlains"}),
    "shape of the coast": (SHORE, dict(mutators=["Archipelago"]), {"Archipelago"}),
    "shape of the relief": (SAND, dict(hills=4, mutators=["Hollow"]), {"Hollow"}),
    "sun": (COLD, dict(mutators=["VEE_MoreSolarPower"]), {"VEE_MoreSolarPower"}),
    "one of a group": (SAND, dict(hills=4, mutators=["Mountain", "Cavern"]), {"Mountain"}),
    "over": (SHORE, dict(hills=4, mutators=["Mountain", "VEE_GravelBeach"], biome="RM_Wastes"), {"Mountain"}),
    "not with": (SAND, dict(mutators=["Dunes", "Junkyard"]), {"Dunes"}),
    "a picture over nothing": (SAND, dict(landmark=("Oasis", "Dry", False)), {"Oasis"}),
    "a picture whose thing is false": (SAND, dict(hills=2, mutators=["Cavern"], landmark=("Cavern", "Low", False)), {"Cavern"}),
    "a kind with no row": (SAND, dict(mutators=["XX_New"], landmark=("XX_Mark", "New", False)), {"XX_New", "XX_Mark"}),
}
TRUE = {
    "dunes on sand": (SAND, dict(mutators=["Dunes", "VEE_MineralDevoid", "VEE_DeepOreDevoid"])),
    "a cavern in a mountain": (SAND, dict(hills=4, mutators=["Cavern"], landmark=("Cavern", "Deep", False))),
    "a mountain": (SAND, dict(hills=4, mutators=["Mountain", "Caves"])),
    "an oasis": (SAND, dict(heat=40.0, mutators=["Oasis"], landmark=("Oasis", "Sweet", False))),
    "fish and steam in the Scald": (FAR, dict(mutators=["SteamGeysers_Increased", "ToxicLake", "AnimalLife_Increased"])),
    "a shore": (SHORE, dict(mutators=["RM_SeaCoast"])),
    "salt on the shore": (SHORE, dict(biome="RM_Wastes", mutators=["RM_SeaCoast", "VEE_SaltPlains"])),
}


def t_each_false_mark_is_named():
    for name, (t, kw, want) in FALSE.items():
        got = names(M.touched(CLEAN, t, **kw), t)
        assert got == want, "%s: named %s, not %s" % (name, sorted(got), sorted(want))


def t_a_true_mark_stays():
    for name, (t, kw) in TRUE.items():
        got = N.untrue(N.Ground(M.touched(CLEAN, t, **kw)), t)
        assert not got, "%s: %s" % (name, got)


def t_the_mend_leaves_no_false_mark():
    p = CLEAN
    for t, kw, _ in FALSE.values():
        if "biome" not in kw:
            p = M.touched(p, t, **dict(kw, mutators=list(dict.fromkeys(p.tiles[t].mutators + kw.get("mutators", [])))))
    q = p.with_tiles(N.mend(N.Ground(p), {}))
    g = N.Ground(q)
    left = [(t, x) for t in q.tiles for x in N.untrue(g, t)]
    assert not left, left[:5]
    assert not any(s.landmark for s in q.tiles.values()), "a false landmark stayed"


def t_a_shore_keeps_its_sea_and_a_mountain_its_rock():
    p = M.touched(M.touched(CLEAN, SHORE, mutators=["CoastalIsland"]), SAND, hills=4, mutators=["Hollow"])
    new = N.mend(N.Ground(p), {})
    coast = {k for (typ, k), r in N.table().items() if "Coast" in r["group"]}
    assert len(coast & set(new[SHORE].mutators)) == 1, new[SHORE].mutators
    assert len(new[SAND].mutators) == 1 and not names(p.with_tiles(new), SAND), new[SAND].mutators
    bare = N.mend(N.Ground(M.touched(CLEAN, SHORE, mutators=[])), {})
    assert len(coast & set(bare[SHORE].mutators)) == 1, "a shore with no mark of a shore stays bare"


def t_the_plans_own_mark_wins_and_a_false_one_stops_the_mend():
    p = M.touched(CLEAN, SAND, hills=1, mutators=["Dunes", "Junkyard"], landmark=("RM_Landmark_JunkField", "Heap", False))
    assert N.mend(N.Ground(p), {SAND: ["Junkyard"]})[SAND].mutators == ["Junkyard"]
    # Dunes names Junkyard in not_with and not the reverse: kept, it still wins.
    new = N.mend(N.Ground(p.with_tiles({SAND: M.touched(p, SAND, landmark=None).tiles[SAND]})), {SAND: ["Dunes"]})
    assert SAND in new and new[SAND].mutators == ["Dunes"], "the kept Dunes and the Junkyard both stay"
    assert not N.untrue(N.Ground(p.with_tiles(new)), SAND), N.untrue(N.Ground(p.with_tiles(new)), SAND)
    # A mark that stands over the group of a kept one goes too.
    got = N.clash(["VEE_GravelBeach", "Mountain"], keep=["Mountain"])
    assert got == {"VEE_GravelBeach": "Mountain"}, "the kept Mountain under a gravel beach: %s" % got
    p = M.touched(CLEAN, SAND, hills=4, mutators=["Junkyard"], landmark=("RM_Landmark_JunkField", "Heap", False))
    try:
        N.mend(N.Ground(p), {SAND: ["Junkyard"]})
    except SystemExit as e:
        assert str(SAND) in str(e) and "Junkyard" in str(e), e
    else:
        raise AssertionError("a mark of the plan on ground that cannot hold it went through")


def t_red_on_the_planet_that_he_saw():
    """The planet of his look of 2026-12-31: the crescent (11825), the ice dunes at 72 F (3855) and the islands in the land are named."""
    p = X.after(P.read_dump(os.path.join(LISTS, "planet_rules_2")), os.path.join(LISTS, "marks_on_rules_2.jsonl"))
    g = N.Ground(p)
    for t, kind in ((11825, "VEE_GravelBeach"), (3855, "IceDunes"), (8898, "CoastalIsland"), (7249, "CoastalIsland")):
        assert ("landmark", kind) in {(typ, k) for typ, k, _ in N.untrue(g, t)}, "tile %d: %s" % (t, N.untrue(g, t))
    with open(os.path.join(LISTS, "marks_on_rules_2_places.csv"), encoding="utf-8") as fh:
        plan = {int(r["tile"]) for r in csv.DictReader(fh)}
    marks = {t for t, s in p.tiles.items() if s.landmark}
    false = {t for t in marks if any(typ == "landmark" for typ, _, _ in N.untrue(g, t))}
    assert len(marks) == 2029 and false == marks - plan, "%d of %d landmarks are false; the plan has %d; of them false %s" % (
        len(false), len(marks), len(plan), [(t, p.tiles[t].landmark[0], N.untrue(g, t)) for t in sorted(false & plan)])


def t_every_kind_of_the_plan_has_a_row():
    sys.path.append(N.PLAN)
    import ideas
    missing = [k for i in ideas.IDEAS for typ, ks in (("mutator", i["mutators"]), ("landmark", i["landmarks"])) for k in ks if (typ, k) not in N.table()]
    assert not missing, missing
    kinds = {k for typ, k in N.table() if typ == "mutator"}
    for (typ, k), r in N.table().items():
        loose = [x for x in r["not_with"] + r["carries"] if x not in kinds]
        assert not loose, "%s names %s, which has no row" % (k, loose)
        assert r["stays"] in ("yes", "no") and (r["stays"] == "yes" or r["why"]), "%s leaves the planet and no word says why" % k
        assert typ == "mutator" or r["stays"] == "no" or r["carries"], "the landmark %s carries nothing" % k


def main():
    bad = 0
    for name, t in sorted(globals().items()):
        if name.startswith("t_"):
            try:
                t()
                print("PASS", name)
            except AssertionError as e:
                bad += 1
                print("FAIL %s: %s" % (name, e))
    print("RESULT: %s" % ("FAIL" if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
