#!/usr/bin/env python3
"""Experiment B (adversary.md): did a void ever change a verdict? Compares, row by row, each voided run of 2026-12-04
with the run that replaced it on the same shipped mod code. The rows are each run folder's checks.json, as the real
scene judge wrote them at the time.

  python3 exp_b_void_twins.py <scene_runs folder>      (D:\\ClaudeWork\\rimmandrake\\scratch\\scene_runs on Archmagi)
Reads files only. No game."""
import json
import os
import sys

RUNS = sys.argv[1]
DIRS = sorted(x for x in os.listdir(RUNS) if x.startswith("20261204T"))


def rows(d):
    try:
        with open(os.path.join(RUNS, d, "checks.json"), encoding="utf-8") as f:
            return {r["id"]: r["verdict"] for r in json.load(f)}
    except (OSError, ValueError):
        return None


def scenario(d):
    return d.split("_", 1)[1].rsplit("_", 2)[0]


def a_pass(lo, hi):
    """-> {scenario: rows} of the last run of each scenario that started in the window (HHMMSS)."""
    t = {}
    for d in DIRS:
        if lo <= d[9:15] <= hi:
            r = rows(d)
            if r is not None:
                t[scenario(d)] = r
    return t


def compare(a, b, label):
    same = diff = only = 0
    flips = []
    for sc in sorted(set(a) & set(b)):
        for rid in sorted(set(a[sc]) | set(b[sc])):
            if rid not in a[sc] or rid not in b[sc]:
                only += 1
            elif a[sc][rid] == b[sc][rid]:
                same += 1
            else:
                diff += 1
                flips.append((sc, rid, a[sc][rid], b[sc][rid]))
    print("%s: %d rows with the same verdict, %d that differ, %d in one run only %s" % (label, same, diff, only, flips))
    return same, diff


def main():
    # no commit changed Source/Game, Source/Kernel or Defs between f6909e98 (5:01 AM) and b7f57b81 (12:48 PM)
    p7 = a_pass("071300", "083600")      # void: its commits were never on origin/main
    v1a = a_pass("091500", "101900")     # void: a list-mate's DLL in the game was older than its source
    v1b = a_pass("105900", "120400")     # counted
    tot = [compare(p7, v1b, "pass 7 (void) against visit 1 pass B (counted)"),
           compare(v1a, v1b, "visit 1 pass A (void) against visit 1 pass B (counted)")]
    for a, b, label in (("20261204T162755_dn_turn_north_ArchSmall_29516", "20261204T171508_dn_turn_north_ArchSmall_7904",
                         "visit 2 dn_turn_north TUNED (void) against the clean rerun"),
                        ("20261204T174728_dn_turn_north_ArchSmall_9404", "20261204T180423_dn_turn_north_ArchSmall_18448",
                         "visit 2 dn_turn_north EXPLORED (void) against the clean rerun")):
        ra, rb = rows(a), rows(b)
        if ra is None or rb is None:
            print("%s: COULD NOT LOOK (a run folder is gone)" % label)
            continue
        tot.append(compare({"x": ra}, {"x": rb}, label))
    print("voided rows compared: %d; verdicts that the void changed: %d" % (sum(s + d for s, d in tot), sum(d for _, d in tot)))
    # every run of the day: a row against the same row in the scenario's run before it
    prev, pairs, changed = {}, 0, []
    for d in DIRS:
        r = rows(d)
        if r is None:
            continue
        sc = scenario(d)
        if sc in prev:
            for k, v in r.items():
                if k in prev[sc][1]:
                    pairs += 1
                    if prev[sc][1][k] != v:
                        changed.append((prev[sc][0], d[9:15], k, prev[sc][1][k], v))
        prev[sc] = (d[9:15], r)
    print("row pairs in consecutive runs of one scenario on 2026-12-04: %d; verdict changes: %d" % (pairs, len(changed)))
    for c in changed:
        if c[0] >= "071300":
            print("  after 7:13 AM:", c)
    return 0


if __name__ == "__main__":
    sys.exit(main())
