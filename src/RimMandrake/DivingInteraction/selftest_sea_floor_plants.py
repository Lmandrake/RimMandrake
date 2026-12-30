#!/usr/bin/env python3
"""Offline selftest of the check in northstar/run_sea_floor_plants_live.py: a sea floor map must hold the plants of its sea.

    python3 src/RimMandrake/DivingInteraction/selftest_sea_floor_plants.py

No game, no bridge. The numbers are readings of 2026-12-29 on 250 x 250 maps: BEFORE the mend each must be a fault, AFTER none.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "northstar"))
import run_sea_floor_plants_live as R  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


def row(sea, listed, wanted, others=0, **more):
    names = sorted(R.roster(sea))
    got = {k: 0 for k in names}
    got.update(dict(zip(names, listed)))
    return dict({"floor": R.floor_of(sea), "listed": got, "plants": sum(listed) + others,
                 "engine": {"wildPlantSpawner.CurrentWholeMapNumDesiredPlants": str(wanted)}}, **more)


def main():
    class Bridge:
        @staticmethod
        def call(tool, params):
            return ["bridge refused"]

    try:
        R.call(Bridge(), "jawa/list_things")
    except R.CouldNotLook as exc:
        check("non-object reply reports could not look", "bridge refused" in str(exc))
    else:
        check("non-object reply reports could not look", False)
    for sea, least in (("RM_TheScald", 8), ("RM_GreySea", 17), ("RM_TwilightSea", 8), ("RM_TheChill", 10)):
        n = len(R.roster(sea))
        check("%s has its list of plants" % sea, n >= least, "%d kinds" % n)
    f = R.faults
    check("Grey before the mend: 716 plants, none of its list", len(f(row("RM_GreySea", [], 5.1, others=716))) == 2)
    check("Twilight before the mend: no plant at all", len(f(row("RM_TwilightSea", [], 0))) == 1)
    check("Chill under a warm tile: none of the 225 wanted", len(f(row("RM_TheChill", [], 225))) == 2)
    check("Grey with the order of sowing unmended: 5027 of 13700", len(f(row("RM_GreySea", [300] * 16 + [227], 13700.5))) == 1)
    check("Grey after the mend", f(row("RM_GreySea", [627] * 16, 13700.5), 3) == [])
    check("4,999 of 10,000 falls short", len(f(row("RM_GreySea", [4999], 10000))) == 1)
    check("5,000 of 10,000 meets the minimum", f(row("RM_GreySea", [5000], 10000)) == [])
    check("too few kinds", len(f(row("RM_GreySea", [7000, 6000], 13700.5), 3)) == 1)
    gone = {"regrown": {"ticks": 10000, "plants": 7, "listed": {"RM_Masonmat": 0}}}
    check("nothing of the list came back", len(f(row("RM_GreySea", [627] * 16, 13700.5, **gone))) == 1)
    back = {"regrown": {"ticks": 10000, "plants": 94, "listed": {"RM_Masonmat": 20}}}
    check("some came back", f(row("RM_GreySea", [627] * 16, 13700.5, **back)) == [])
    print("%d FAILED" % len(FAILS) if FAILS else "all passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
