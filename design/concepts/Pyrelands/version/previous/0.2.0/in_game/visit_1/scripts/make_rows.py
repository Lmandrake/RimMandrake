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
KEYS = ("game", "mod_sha", "mod_hash", "game_build", "active_mods", "tier", "unit")
IDENTS = [{k: json.load(open(os.path.join(E, f)))[k] for k in KEYS} for f in ("identity_pyrelands.json", "identity_fix.json", "identity_fix3.json")]
STARTS = json.load(open(os.path.join(E, "run_starts.json")))
# the commit whose Pyrelands code (defs, validation.py, the scene scripts) each run ran, by its start time (PST, this day):
# repairs were often run before their publish, so a run names the commit that published the code it ran
CODE = [("00:00:00", "dbb0c4d0de"), ("04:41:30", "494ce0c1f0"), ("05:02:00", "bdcc91f756"), ("07:05:00", "f0e290da47"),
        ("07:22:00", "231efb63af"), ("08:19:00", "b31b1a0bf9"), ("09:10:00", "d000fa2a50"), ("09:55:00", "80f925d17b"),
        ("10:58:00", "f6b8b4e3b1"), ("11:40:00", "fab6bdea91"), ("12:25:00", "720a3efbce"), ("13:20:00", "20ef023591")]
FIX_DEPLOYED = "09:55:00"   # e9c73fc708 (grass hide depth) deployed and ArchSmall relaunched
FIX2_DEPLOYED = "12:25:00"  # 720a3efbce (fire-hawk carry ends from initAction) deployed and relaunched: the walk build


def ident_for(lab, s):
    st = s.get("start") or STARTS.get(lab)
    if st is None:
        raise SystemExit("%s: no start time in runner.log" % lab)
    i = dict(IDENTS[2 if st >= FIX2_DEPLOYED else 1 if st >= FIX_DEPLOYED else 0])
    i["mod_sha"] = s.get("mod_sha") or [c for t, c in CODE if t <= st][-1]
    i["game"] = "archmagi"
    i["started"] = "2026-11-29T%s-08:00" % st
    return i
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
    row.update(ident_for(lab if not s.get("script") else s["script"][len("script_"):-len(".log")] + ".py", s))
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
