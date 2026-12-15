#!/usr/bin/env python3
"""Markdown: the category count table and one table per mod from whole_run_study_2026-12-15/<Mod>.json."""
import json, os, sys, collections, re
D = sys.argv[1]
MODS = "DirectSun ExplosiveKnockback FlowWorks GimmeSomeSlack Graffiti Ignition LeaningScrub Pyrelands UtilityCreatures WreckedMachines".split()
def cell(x, n):
    s = re.sub(r"\s+", " ", str(x if x is not None else "")).replace("|", "/").strip()
    return s if len(s) <= n else s[:n - 1].rstrip() + "…"  # cut-ok: a table cell; the whole text is in the mod's JSON
def tag(basis):
    b = str(basis or "").strip()
    for t in ("MEASURED", "COUNT", "GUESS"):
        if b.upper().startswith(t): return t
    return "unknown" if not b or b.lower().startswith(("unknown", "could not")) else cell(b, 12)
out = [
    "| mod | checks | (a) | (b) | (c) | (d) | destroys and rebuilds its site on a saved map that holds it |",
    "|---|---|---|---|---|---|---|",
]
tot = collections.Counter()
rows_by = {m: json.load(open(os.path.join(D, m + ".json"))) for m in MODS}
for m in MODS:
    rows = rows_by[m]; c = collections.Counter(r["category"] for r in rows); tot.update(c)
    rb = sum(1 for r in rows if r.get("rebuilds_site") == "yes"); unk = sum(1 for r in rows if r.get("rebuilds_site") == "unknown")
    out.append("| %s | %d | %d | %d | %d | %d | %d yes, %d unknown |" % (m, len(rows), c["a"], c["b"], c["c"], c["d"], rb, unk))
out.append("| **all** | **%d** | **%d** | **%d** | **%d** | **%d** | |" % (sum(tot.values()), tot["a"], tot["b"], tot["c"], tot["d"]))
print("\n".join(out)); print()
for m in MODS:
    print("#### %s\n" % m)
    print("| check | what it reads | ticks today | cheapest | ticks it needs, or why | saves s per visit | site rebuilt on a saved map |")
    print("|---|---|---|---|---|---|---|")
    for r in rows_by[m]:
        t = r.get("ticks"); tt = "%s (%s)" % (t if t is not None else "unknown", tag(r.get("ticks_basis"))) if t is not None else "unknown"
        need = ("%s: " % r["cheap_ticks"] if r.get("cheap_ticks") not in (None, "") else "") + cell(r.get("why"), 110)
        sv = r.get("saved_s_per_visit"); svs = "%s (%s)" % (sv, tag(r.get("saved_basis"))) if sv not in (None, "", 0, "0") else "-"
        print("| `%s` | %s | %s | (%s) | %s | %s | %s |" % (r["id"], cell(r.get("claim"), 110), tt, r["category"], need, svs, r.get("rebuilds_site") or "unknown"))
    print()
