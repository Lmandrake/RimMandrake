"""selftest_walk_battery_lookup.py -- human_review.battery_ids finds a battery of a station that walk_order.plan moved out of
the old gallery's two regions (the grouped 0.4.0 walk, GSS in-game visit 2, 2026-12-12: walk_save.py stopped on
'battery at (17, 34) not found', because the lookup read only REGION and REGION2).
Run: python3 src/RimMandrake/GimmeSomeSlack/review/selftest_walk_battery_lookup.py   exit 0 PASS, 1 FAIL."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GSS = os.path.dirname(HERE)
sys.path[:0] = [GSS, os.path.join(GSS, "northstar"), os.path.join(os.path.dirname(GSS), "Utils")]
import human_review as H  # noqa: E402

BATTERIES = {(17, 34): "Battery101", (100, 50): "Battery102", (16, 241): "Battery103"}   # planned bay, REGION, REGION2


def call(tool, **kw):
    assert tool == "jawa/list_things" and kw.get("defName") == "Battery", (tool, kw)
    x, z, w, h = map(int, kw["rect"].split(","))
    return {"things": [{"x": c[0], "z": c[1], "id": i} for c, i in BATTERIES.items() if x <= c[0] < x + w and z <= c[1] < z + h]}


def main():
    fails = []
    got = H.battery_ids(call, [(17, 34), (100, 50), (16, 241), (5, 5)])
    want = {(17, 34): "Battery101", (100, 50): "Battery102", (16, 241): "Battery103"}
    if got != want:
        fails.append("battery_ids read %s, want %s (a cell with no battery is left out)" % (got, want))
    print("selftest_walk_battery_lookup: %s" % ("PASS" if not fails else "FAIL " + "; ".join(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
