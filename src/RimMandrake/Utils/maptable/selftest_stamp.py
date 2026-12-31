#!/usr/bin/env python3
"""Selftest of the stamp of the marked places, offline: the list in git on the planet that it was made for, and planted cases. No game.
Run: python3 src/RimMandrake/Utils/maptable/selftest_stamp.py"""
import collections
import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import needs             # noqa: E402
import planet as P       # noqa: E402
import record as R       # noqa: E402
import repaint as X      # noqa: E402
import stamp as S        # noqa: E402
import worldrules as W   # noqa: E402

LISTS = os.path.join(W.REPO, "world", "map_table")
MARKS, _ = S.plan_of(S.PLAN)


def called(s):
    return [m for m in s.mutators if ("mutator", m) in MARKS] + ([s.landmark[0]] if s.landmark and ("landmark", s.landmark[0]) in MARKS else [])


def t_a_mark_that_the_plan_does_not_place_goes():
    marks = {("mutator", "Oasis"), ("mutator", "Cavern"), ("landmark", "Oasis"), ("landmark", "Cavern")}
    row = lambda idea, muts, lm, name: dict(idea=idea, mutators=muts, landmark=lm, name=name)
    tiles = {1: P.Tile(1, "a", mutators=["Oasis", "River"], landmark=("Oasis", "Delistia Oasis", False)),       # old, not in the plan
             2: P.Tile(2, "a", mutators=["Cavern"], landmark=("Valley", "Old Valley", False)),                  # its landmark is of no called-out kind
             3: P.Tile(3, "a", mutators=["River"], landmark=("Valley", "Old Valley", False)),                   # the plan puts a mark here
             4: P.Tile(4, "a", mutators=["River"], landmark=("Valley", "Old Valley", False)),                   # nothing to do
             5: P.Tile(5, "a", mutators=["Cavern"]),                                                            # a kind with no landmark of its own
             6: P.Tile(6, "a", mutators=["Oasis"], landmark=("Oasis", "Sweet", False)),                         # as the plan wants it
             7: P.Tile(7, "a", mutators=["River"], landmark=("RM_Landmark_Uplink", "Tall Ear", False))}         # our own landmark, no longer in the plan
    new = S.stamp(tiles, marks, {3: [row("Oasis", "Oasis", "Oasis", "Two Cups")], 5: [row("Uplink", "AncientUplink", "", "Tall Ear")], 6: [row("Oasis", "Oasis", "Oasis", "Sweet")]})
    want = {1: (["River"], None), 2: ([], ("Valley", "Old Valley", False)), 3: (["River", "Oasis"], ("Oasis", "Two Cups", False)),
            5: (["AncientUplink"], ("RM_Landmark_Uplink", "Tall Ear", False)), 7: (["River"], None)}
    got = {t: (s.mutators, s.landmark) for t, s in new.items()}
    assert got == want, got
    assert tiles[1].mutators == ["Oasis", "River"], "the stamp wrote on the planet that it was given"
    assert all(("landmark", k) in MARKS for k in S.OWN.values()), "plan_of omits stamp.py's own landmarks"


def t_the_list_in_git_leaves_only_the_plan():
    """marks_on_rules_2.jsonl, on the repainted planet: each called-out mark is one that build.py placed there, with its name, and nothing else changed."""
    p = P.read_dump(os.path.join(LISTS, "planet_rules_2"))
    q = X.after(p, os.path.join(LISTS, "marks_on_rules_2.jsonl"))
    plan = collections.defaultdict(list)
    with open(os.path.join(LISTS, "marks_on_rules_2_places.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            plan[int(r["tile"])].append(r)
    old = {t for t, s in p.tiles.items() if called(s)}
    have = {t for t, s in q.tiles.items() if called(s)}
    assert len(old) > 2000, "the planet before carries only %d marked tiles: this test reads the wrong planet" % len(old)
    assert have == set(plan), "%d tiles carry a mark that the plan does not place, %d lack one" % (len(have - set(plan)), len(set(plan) - have))
    for t, rows in plan.items():
        s = q.tiles[t]
        assert s.landmark and s.landmark[1] in {r["name"] for r in rows}, "tile %d is called %s" % (t, s.landmark)
        assert all(m in s.mutators for r in rows for m in r["mutators"].split(";")), "tile %d lacks a mutator of its mark: %s" % (t, s.mutators)
    for t, s in q.tiles.items():
        fields = {f for f, _, _ in p.tiles[t].changes(s)}
        assert fields <= {"mutators", "landmark"}, "tile %d changes in %s" % (t, fields)
        if t not in plan:
            assert [m for m in p.tiles[t].mutators if ("mutator", m) not in MARKS] == s.mutators, "tile %d lost a mark of another kind" % t


def t_a_stamp_twice_changes_nothing():
    p = P.read_dump(os.path.join(LISTS, "planet_rules_2"))
    q = X.after(p, os.path.join(LISTS, "marks_on_rules_2.jsonl"))
    with open(os.path.join(LISTS, "marks_on_rules_2_places.csv"), encoding="utf-8") as fh:
        plan = collections.defaultdict(list)
        for r in csv.DictReader(fh):
            plan[int(r["tile"])].append(r)
    again = {t: s for t, s in S.stamp(q.tiles, MARKS, plan).items() if set(s.mutators) != set(q.tiles[t].mutators) or s.landmark != q.tiles[t].landmark}
    assert not again, "a second stamp changes %d tiles" % len(again)


def real():
    """The repainted planet and the marks that build.py placed on it."""
    plan = collections.defaultdict(list)
    with open(os.path.join(LISTS, "marks_on_rules_2_places.csv"), encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            plan[int(r["tile"])].append(r)
    return P.read_dump(os.path.join(LISTS, "planet_rules_2")), dict(plan)


def t_each_mark_of_the_whole_stamp_is_true_of_its_tile():
    p, plan = real()
    q = p.with_tiles(S.whole(p, MARKS, plan))
    g = needs.Ground(q)
    bad = [(t, needs.untrue(g, t)) for t in q.tiles if needs.untrue(g, t)]
    assert not bad, bad[:5]
    assert {t for t, s in q.tiles.items() if s.landmark} == set(plan), "a landmark stands where the plan has none"
    assert all(m in q.tiles[t].mutators for t, rows in plan.items() for r in rows for m in r["mutators"].split(";") if m), "the mend took a mark of the plan"
    assert not S.whole(q, MARKS, plan), "a second stamp changes the planet again"
    hot = {t for t, s in q.tiles.items() if S.RADIATION in s.mutators}
    wastes = [t for t, s in q.tiles.items() if s.biome == "RM_Wastes"]
    assert len(hot) == round(len(wastes) / 20) and hot <= set(wastes) and not hot & set(plan), hot


def t_a_false_mark_of_the_plan_stops_the_stamp():
    p, plan = real()
    sea = next(t for t, s in p.tiles.items() if s.biome in P.SEAS and all(p.tiles[n].biome in P.SEAS for n in p.near(t)))
    plan[sea] = [dict(idea="Cavern", mutators="Cavern", landmark="Cavern", name="Planted")]
    try:
        S.whole(p, MARKS, plan)
    except SystemExit as e:
        assert str(sea) in str(e), e
    else:
        raise AssertionError("a cavern in the open sea was stamped")


def t_the_lone_islands_are_land_in_the_open_sea():
    p, _ = real()
    new = S.islands(p)
    assert len(new) == 8 and all(p.tiles[t].biome in P.SEAS and s.biome not in P.SEAS and s.elev > 0 for t, s in new.items()), new
    try:
        S.islands(p.with_tiles(new))
    except SystemExit as e:
        assert "not open sea" in str(e), e
    else:
        raise AssertionError("an island was put on an island")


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
