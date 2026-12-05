#!/usr/bin/env python3
"""The fixture of validation_aerial.py --wire-clicks lone, offline: can its "cell" trial pass on the shipped rule?

The trial kills b (its span to a already cut) and c (its span to a up), then clicks Unlink wire from a on b's cell and wants only
the cord toward b gone. AerialMath.UnlinkCordClick takes every orphan cord whose dead pole stood within one cell of the click, or
whose straight line from the anchor to the wire's end passes within CordClickReach of the clicked cell's centre. A cord that falls
because its far pole died aims at that pole's cell centre (CompAerialAnchor.PostDeSpawn: towardX NaN). So when c stands on the line
from a through b, the click on b's cell also takes the cord toward c, and the trial reads FAIL (class MOD) on a correct mod.

The rule is mirrored here in a few lines (UnlinkCordClick and SegmentDistance); CordClickReach and the default span reach are read
from the C# source, so a changed constant changes this check too.

    python3 src/RimMandrake/GimmeSomeSlack/northstar/selftest_gss_wire_click_fixture.py        exit 0 PASS, 1 FAIL
"""
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MOD = os.path.dirname(HERE)
sys.path.insert(0, MOD)
import validation_aerial as VA  # noqa: E402


def constant(path, pattern):
    with open(os.path.join(MOD, path), encoding="utf-8") as f:
        m = re.search(pattern, f.read())
    if not m:
        raise SystemExit("could not look: %s has no %r" % (path, pattern))
    return float(m.group(1))


REACH = constant("Source/Aerial/AerialMath.cs", r"const float CordClickReach = ([0-9.]+)f;")
MAX_SPAN = constant("Source/Aerial/AerialSettings.cs", r"public static float maxSpan = ([0-9.]+)f;")


def segment_distance(ax, az, bx, bz, px, pz):
    dx, dz = bx - ax, bz - az
    l2 = dx * dx + dz * dz
    t = 0.0 if l2 <= 1e-6 else max(0.0, min(1.0, ((px - ax) * dx + (pz - az) * dz) / l2))
    return math.hypot(ax + t * dx - px, az + t * dz - pz)


def taken(anchor, cord, click):
    """AerialMath.UnlinkCordClick for one orphan cord and a click off the anchor's own cell."""
    toward, aim = cord
    if max(abs(click[0] - toward[0]), abs(click[1] - toward[1])) <= 1:
        return True
    return segment_distance(anchor[0] + 0.5, anchor[1] + 0.5, aim[0], aim[1], click[0] + 0.5, click[1] + 0.5) <= REACH


def main():
    fails = []
    rect, (a, b, c, d) = VA.wire_click_cells((150, 150))
    # the cut a-b half, re-tagged to b's cell when b dies; its end lies at the cut (cut:a,b cuts at the middle)
    cord_b = (b, ((a[0] + b[0]) / 2 + 0.5, (a[1] + b[1]) / 2 + 0.5))
    # the a-c span, up when c died: its cord aims at c's cell centre
    cord_c = (c, (c[0] + 0.5, c[1] + 0.5))
    if not taken(a, cord_b, b):
        fails.append("the click on b's cell does not take the cord toward b")
    if taken(a, cord_c, b):
        line = segment_distance(a[0] + 0.5, a[1] + 0.5, cord_c[1][0], cord_c[1][1], b[0] + 0.5, b[1] + 0.5)
        fails.append("the click on b's cell also takes the cord toward c (its line passes %.2f cell from b's centre; reach %.2f)"
                     % (line, REACH))
    for name, (i, j) in (("a-b", (a, b)), ("a-c", (a, c)), ("a-d", (a, d))):
        if math.hypot(i[0] - j[0], i[1] - j[1]) > MAX_SPAN:
            fails.append("%s is longer than the default span reach %.0f" % (name, MAX_SPAN))
    x0, z0, w, h = rect
    if not all(x0 <= p[0] < x0 + w and z0 <= p[1] < z0 + h for p in (a, b, c, d)):
        fails.append("a mast stands outside the cleared rect %r" % (rect,))
    if len({a, b, c, d}) != 4:
        fails.append("two masts share a cell")
    for f in fails:
        print("FAIL  " + f)
    print("%s  wire-click fixture: %d problem(s)" % ("FAIL" if fails else "PASS", len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
