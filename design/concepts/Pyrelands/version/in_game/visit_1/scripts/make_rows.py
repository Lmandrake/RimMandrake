#!/usr/bin/env python3
"""Build rows.jsonl for Pyrelands 0.2.0 visit 1: the rows other writers appended (the testq lane) are kept as they are;
this visit's own rows (by = BY) are rebuilt from scripts/rows_spec.json and the result JSONs (evidence/pv1_<label>.json)
or a script log. A verdict is the chain's own component verdicts (and a judge's word where the scene owes one), never typed.
python3 make_rows.py [--check]"""
import json, os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); VD = os.path.dirname(H); E = os.path.join(VD, "evidence")
ROOT = os.path.normpath(os.path.join(VD, *[".."] * 6)); REL = os.path.relpath(VD, ROOT)
BY = "visit_1/scripts/make_rows.py"
T = json.load(open(os.path.join(ROOT, "design/concepts/Pyrelands/version/test_table.json")))["tests"]
SPEC = json.load(open(os.path.join(H, "rows_spec.json")))
IDENT = json.load(open(os.path.join(E, "identity_pyrelands.json")))
IDENT = {k: IDENT[k] for k in ("game", "mod_sha", "mod_hash", "game_build", "active_mods", "tier", "unit")}
IDENT["game"] = "archmagi"
HELD = ["weather: Clear locked at the site's start", "storyteller quiet, incident queue cleared"]
OUT = {"PASS": "SUCCESS", "FAIL": "MOD FAILURE"}


def judge_word(path, want):
    t = open(os.path.join(E, path)).read()
    return re.search(want, t) is not None


def row_of(s):
    tid, lab = s["test"], s["label"]
    cmd = s.get("command") or T[tid]["command"]
    if s.get("script"):
        p = os.path.join(E, s["script"]); txt = open(p, errors="replace").read()
        v = "PASS" if re.search(r"^PASS", txt, re.M) else "FAIL" if re.search(r"^FAIL", txt, re.M) else "UNMEASURED"
        det = ([l for l in txt.splitlines() if l.startswith(("PASS", "FAIL", "UNMEASURED"))] or [""])[-1]
    else:
        p = os.path.join(E, "pv1_%s.json" % lab)
        m = re.search(r"--chains (\S+)", cmd); ch = m.group(1).split(",")
        cs = [c for c in json.load(open(p))["components"] if c.get("chain") in ch and not str(c.get("name")).startswith("skipped")]
        if s.get("components"):
            cs = [c for c in cs if c["name"] in s["components"]]
        if s.get("drop"):
            cs = [c for c in cs if c["name"] not in s["drop"]]
        vs = [c["verdict"] for c in cs]
        for j in s.get("judges", []):      # a scene's owed judge clause: its component reads UNMEASURED 'owed'
            ok = judge_word(j["file"], j["want"])
            vs = [x for x, c in zip(vs, cs) if c["name"] != j.get("replaces")] + ["PASS" if ok else "FAIL"]
            cs = [c for c in cs if c["name"] != j.get("replaces")] + [{"name": "judge:" + j["file"], "verdict": "PASS" if ok else "FAIL"}]
        v = "FAIL" if "FAIL" in vs else "PASS" if vs and all(x == "PASS" for x in vs) else "UNMEASURED"
        det = "; ".join("%s %s" % (c["name"], c["verdict"]) for c in cs)
    outcome = s.get("outcome") or OUT.get(v, "COULD NOT LOOK")
    row = {"test": tid, "verdict": v, "outcome": outcome, "spoiled_by": s.get("spoiled_by"), "forbidden": s.get("forbidden", []),
           "site_checked": True, "command": cmd, "evidence": os.path.join(REL, os.path.relpath(p, VD)),
           "held": s.get("held", HELD), "detail": s.get("detail", det), "run": lab, "by": BY,
           "site": s.get("site", "NS_Pyrelands_site_1_417df172fdb5_v020v1small (tile 190), gate B CLEAN")}
    for k in ("class", "note", "repair", "mod_fix", "unrepaired", "owner", "unfixed", "filed", "classed", "judge_note"):
        if s.get(k):
            row[k] = s[k]
    if row["outcome"] not in ("SUCCESS", "MOD FAILURE"):
        row["verdict"] = "UNMEASURED"
    if row["outcome"] == "MOD FAILURE":
        row["verdict"] = "FAIL"; row.setdefault("class", "MOD")
    row.update(IDENT)
    return row


def main():
    rp = os.path.join(VD, "rows.jsonl")
    others = [json.loads(l) for l in open(rp) if l.strip()] if os.path.exists(rp) else []
    others = [r for r in others if r.get("by") != BY]
    mine = [row_of(s) for s in SPEC]
    if "--check" not in sys.argv:
        with open(rp, "w") as f:
            f.write("".join(json.dumps(r) + "\n" for r in others + mine))
    last = {}
    for r in others + mine:
        last[r["test"]] = r
    for r in mine:
        print("%-34s %-22s %-10s %s" % (r["test"], r["run"], r["verdict"], r["outcome"]))
    print("--- last row per test: %d tests" % len(last))
    for k, r in sorted(last.items()):
        if r["verdict"] != "PASS":
            print("NOT PASS", k, r["verdict"], r.get("outcome"), r.get("class", ""))


main()
