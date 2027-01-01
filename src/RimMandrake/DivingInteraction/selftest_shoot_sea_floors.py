#!/usr/bin/env python3
"""Offline selftest for northstar/shoot_sea_floors.py (thickest view selection on full and small maps).

    python3 src/RimMandrake/DivingInteraction/selftest_shoot_sea_floors.py

No game, no bridge. Guards against empty sweep ranges when --size is smaller than the wide view plus its margin
(size <= 123 for VIEWS['wide'] = 118 x 63).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "northstar"))
import shoot_sea_floors as S  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


def main():
    try:
        S.thickest([], 250, *S.VIEWS["wide"][1:])
    except S.floors.CouldNotLook:
        check("empty map raises CouldNotLook", True)
    else:
        check("empty map raises CouldNotLook", False)

    _, wide_w, wide_h = S.VIEWS["wide"]
    _, near_w, near_h = S.VIEWS["near"]

    # Normal 250x250 map: picks the heavier cluster near (160, 170) over a single small beast at (80, 80).
    beasts_250 = [
        ("RM_Small", 80, 80, 0.5),
        ("RM_Big", 160, 170, 2.0),
        ("RM_Big", 162, 172, 2.0),
    ]
    x, z = S.thickest(beasts_250, 250, wide_w, wide_h)
    check("250x250 wide centers near dense cluster", abs(x - 160) <= 10 and abs(z - 170) <= 10, "(%d, %d)" % (x, z))

    # Regression: size=120 and size=123 make range(w // 2 + 3, size - w // 2 - 2, 3) empty for wide (w=118).
    for size in (120, 123):
        beasts_small = [("RM_Big", 60, 80, 2.0), ("RM_Big", 62, 82, 2.0)]
        try:
            x, z = S.thickest(beasts_small, size, wide_w, wide_h)
            ok = x == size // 2 and 0 <= z < size and abs(z - 80) <= 10
            check("size=%d wide falls back to midpoint x and picks cluster z" % size, ok, "(%d, %d)" % (x, z))
        except Exception as exc:
            check("size=%d wide falls back to midpoint x and picks cluster z" % size, False, repr(exc))

    # Size 50: wide has both axes empty -> (25, 25); near has empty x and active z -> (25, near 20).
    beasts_tiny = [("RM_Big", 20, 20, 1.5)]
    x, z = S.thickest(beasts_tiny, 50, wide_w, wide_h)
    check("size=50 wide falls back to map center", (x, z) == (25, 25), "(%d, %d)" % (x, z))
    x, z = S.thickest(beasts_tiny, 50, near_w, near_h)
    check("size=50 near falls back to midpoint x and sweeps z", x == 25 and abs(z - 20) <= 5, "(%d, %d)" % (x, z))

    # Both axes narrower than near view + margin (size=30): both views fall back to (15, 15).
    for label, (w, h) in (("wide", (wide_w, wide_h)), ("near", (near_w, near_h))):
        x, z = S.thickest([("RM_Big", 10, 10, 1.5)], 30, w, h)
        check("size=30 %s falls back to map center" % label, (x, z) == (15, 15), "(%d, %d)" % (x, z))

    print("%d FAILED" % len(FAILS) if FAILS else "all passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
