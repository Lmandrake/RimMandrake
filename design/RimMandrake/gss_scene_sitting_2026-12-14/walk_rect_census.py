#!/usr/bin/env python3
"""walk_rect_census.py - which rects of the walk save hold the staged things: the arrival brief's grid key, or walk_stage.json's `rect`.

Read-only, offline (reads the .rws file; no game). Counts the things of the save (a `<def>`, `<id>`, `<map>`, `<pos>` run) whose cell lies in
each station's rect, once for the rect of `walk_stage.json` and once for the rect of the grid key in `walk_brief/arrival_2.md`.
    python3 design/RimMandrake/gss_scene_sitting_2026-12-14/walk_rect_census.py <path to the .rws>
A save that holds no thing in either rect, or a brief that has no grid key, says so and exits 2. Prints one table, exit 0.
"""
import collections
import json
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
VER = os.path.join(ROOT, "design", "concepts", "GimmeSomeSlack", "version")
THING = re.compile(r"<def>([^<]+)</def>\s*<id>[^<]*</id>\s*<map>\d+</map>\s*<pos>\((-?\d+), (-?\d+), (-?\d+)\)</pos>")


def brief_key():
    out = {}
    for line in open(os.path.join(VER, "walk_brief", "arrival_2.md"), encoding="utf-8"):
        m = re.match(r"\|\s*GimmeSomeSlack\s*\|\s*\d+\s*\|\s*(\w+)\s*\|\s*(\d+), (\d+), (\d+), (\d+)\s*\|", line)
        if m:
            out[m.group(1)] = tuple(int(x) for x in m.groups()[1:])
    return out


def inside(r, x, z):
    return r[0] <= x < r[0] + r[2] and r[1] <= z < r[1] + r[3]


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    things = [(m.group(1), int(m.group(2)), int(m.group(4))) for m in THING.finditer(open(argv[0], encoding="utf-8", errors="replace").read())]
    key = brief_key()
    stations = json.load(open(os.path.join(VER, "walk_stage.json"), encoding="utf-8"))["stations"]
    if not things or not key:
        print("CANNOT LOOK: %d things read from the save, %d rects in the brief's grid key" % (len(things), len(key)))
        return 2
    rects = [r for s in stations for r in (s["rect"], key.get(s["name"])) if r]
    if not any(inside(r, x, z) for r in rects for _, x, z in things):
        print("CANNOT LOOK: no things inside any station rect in the stage or brief")
        return 2
    print("%d things in the save; the station's things = what lies in its rect" % len(things))
    print("| station | json rect | things there (own `RM_` things) | brief rect | things there (own `RM_` things) |\n|---|---|---|---|---|")
    for s in stations:
        row = []
        for r in (tuple(s["rect"]), key.get(s["name"])):
            ts = [d for d, x, z in things if r and inside(r, x, z)]
            own = collections.Counter(d for d in ts if d.startswith("RM_"))
            row.append("%s | %d (%d%s)" % (", ".join(map(str, r)) if r else "none", len(ts), sum(own.values()),
                                           ": " + ", ".join("%s x%d" % kv for kv in own.most_common(2)) if own else ""))
        print("| %s | %s | %s |" % (s["name"], row[0], row[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
