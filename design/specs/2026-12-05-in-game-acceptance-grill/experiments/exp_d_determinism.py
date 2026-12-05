#!/usr/bin/env python3
"""Experiment D (adversary.md): how much of a scenario's kept readings is bit-identical between two passes of
2026-12-04? Pass 7 (7:13 AM), visit 1 pass A (9:15 AM) and visit 1 pass B (10:59 AM) ran the same shipped mod code.
Visit 2 (3:18 PM) ran after b7f57b81 (ash eligibility) and c98c4c4f, cc57935b (the sky).

  python3 exp_d_determinism.py <scene_runs folder>
Reads files only. No game."""
import json
import os
import sys

RUNS = sys.argv[1]
DIRS = sorted(x for x in os.listdir(RUNS) if x.startswith("20261204T") and "_dn_" in x)


def load(d):
    try:
        with open(os.path.join(RUNS, d, "readings.json"), encoding="utf-8") as f:
            rd = json.load(f)
    except (OSError, ValueError):
        return None
    out = {}
    for sc, mem in (rd.get("members") or {}).items():
        for k, v in (mem.get("readings") or {}).items():
            out[sc + "/" + k] = json.dumps(v.get("v") if isinstance(v, dict) and "v" in v else v, sort_keys=True)
    return out


def a_pass(lo, hi):
    t = {}
    for d in DIRS:
        if lo <= d[9:15] <= hi:
            r = load(d)
            if r:
                t[d.split("_", 1)[1].rsplit("_", 2)[0]] = r
    return t


def main():
    p = {"pass 7": a_pass("071300", "082700"), "visit 1 pass A": a_pass("091500", "101800"),
         "visit 1 pass B": a_pass("105900", "115800"), "visit 2": a_pass("151800", "161900")}
    for a, b in (("pass 7", "visit 1 pass A"), ("visit 1 pass A", "visit 1 pass B"), ("pass 7", "visit 1 pass B"),
                 ("visit 1 pass B", "visit 2"), ("pass 7", "visit 2")):
        tot = same = 0
        for sc in set(p[a]) & set(p[b]):
            ks = set(p[a][sc]) & set(p[b][sc])
            tot += len(ks)
            same += sum(1 for k in ks if p[a][sc][k] == p[b][sc][k])
        if not tot:
            print("%s against %s: COULD NOT LOOK (no run folder with readings)" % (a, b))
            continue
        print("%s against %s: %d of %d readings bit-identical (%.1f%%)" % (a, b, same, tot, 100.0 * same / tot))
    return 0


if __name__ == "__main__":
    sys.exit(main())
