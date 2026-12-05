#!/usr/bin/env python3
"""Ground truth (an over-approximation) for the replay: which checks' declared C# members reach each planted member,
following calls by name across every shipped C# file of Graffiti (not only the declared ones).
Then compare with each variant (each replay_out_<variant>.json beside this script)'s replay_out_<variant>.json: a check the truth names and the relation left untouched
is a MISS (the relation would keep a stale PASS)."""
import glob
import json
import os
import sys

REPO, CLONE = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(REPO, "src/RimMandrake/rimflow"))
import rerun_relation as RR  # noqa: E402
sys.argv = sys.argv[:1] + [REPO, CLONE]
import importlib.util  # noqa: E402
spec = importlib.util.spec_from_file_location("rg", os.path.join(os.path.dirname(os.path.abspath(__file__)), "replay_graffiti.py"))
rg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rg)

MOD = "src/RimMandrake/Graffiti"
units = {}
for p in glob.glob(os.path.join(CLONE, MOD, "Source", "**", "*.cs"), recursive=True):
    if "/SelfTest/" in p:
        continue
    rel = os.path.relpath(p, CLONE)
    units[rel] = RR.cs_units(open(p, encoding="utf-8").read()) or {}
byname = {}
for f, us in units.items():
    for k, u in us.items():
        if u.kind != "file":
            byname.setdefault(u.name, []).append((f, k))


def type_of(u):
    t = u
    while t is not None and t.kind != "type":
        t = t.parent
    return t


def start(parts):
    got = set()
    for p in parts:
        f, _, names = p.partition("::")
        f = MOD + "/" + f
        names = set(names.split(","))
        for k, u in units.get(f, {}).items():
            t = u
            while t is not None and t.name not in names:
                t = t.parent
            if t is not None and u.kind != "file":
                got.add((f, k))
    return got


def reach(parts):
    seen, todo = set(), list(start(parts))
    while todo:
        f, k = todo.pop()
        if (f, k) in seen:
            continue
        seen.add((f, k))
        u = units[f][k]
        for w in u.refs:
            hits = [x for x in byname.get(w, ()) if units[x[0]][x[1]].kind != "type"]
            if len(hits) == 1 or all(x[0] == f for x in hits):   # a unique callee, or same-file overloads
                todo.extend(x for x in hits if x not in seen)
    return seen


rows = rg.plan_rows()
R = {chk: reach(r["parts"]) for chk, r in rows.items()}
PLANT_MEMBER = {name: (path, __import__("re").search(r"(\w+)\\\(", anc).group(1)) for name, path, anc, _ in rg.PLANTS}
variants = [os.path.basename(p)[len("replay_out_"):-5] for p in glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "replay_out_*.json"))]
for v in sorted(variants):
    d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "replay_out_%s.json" % v)))
    print("### variant", v)
    tot_miss = 0
    for p in d["plants"]:
        path, mem = PLANT_MEMBER[p["plant"]]
        truth = sorted(c for c, s in R.items() if any(f == path and units[f][k].name == mem for f, k in s))
        got = set(p["A"]["touched_ids"]) | set(p["A"]["unreadable_ids"])
        miss = sorted(set(truth) - got)
        tot_miss += len(miss)
        print("  %-40s truth %2d  relation %2d  MISS %2d %s" % (p["plant"], len(truth), len(got), len(miss), miss[:6]))
    print("  total misses:", tot_miss)
