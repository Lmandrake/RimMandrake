#!/usr/bin/env python3
"""Pyrelands 0.3.0 visit 1: each row of scripts/rows_spec.json -> one row through `maturation.py visit-row` (which stamps `at`).
The verdict is the run's own component verdicts (filtered to the check's chains, then to `components` when named), never typed;
an outcome other than SUCCESS / MOD FAILURE writes UNMEASURED. A spec row already written (its `run` in rows.jsonl) is skipped.
python3 rows.py [--dry]"""
import json, os, re, subprocess, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__)); VD = os.path.dirname(H); E = os.path.join(VD, "evidence")
ROOT = os.path.normpath(os.path.join(VD, *[".."] * 6)); REL = os.path.relpath(VD, ROOT)
T = json.load(open(os.path.join(ROOT, "design/concepts/Pyrelands/version/test_table.json")))["tests"]
SPEC = json.load(open(os.path.join(H, "rows_spec.json")))
IDENT = open(os.path.join(E, "identity_pyrelands.json")).read().strip()
HELD = ["weather: Clear locked at the site's start", "storyteller quiet, incident queue cleared",
        "fireClockEnabled held off for the reload's 1,500 settle ticks only (northstar_site.settle_site, 5826c85823)"]
OUT = {"PASS": "SUCCESS", "FAIL": "MOD FAILURE"}
SITES = {"fixture": "NS_Pyrelands_site_1_417df172fdb5_v030v1big (tile 4326), gate B CLEAN",
         "registered": "NS_Pyrelands_site_1_417df172fdb5_v030 (tile 4326, test_site_saves pyrelands), built from v030v1big",
         "burning": "NS_Pyrelands_site_1_417df172fdb5_v030v1big (tile 4326) before 5826c85823: every reload lit the opening front",
         "visit5": "NS_Pyrelands_site_1_417df172fdb5_visit5 (tile 1496, registered until this visit)",
         "t17": "NS_Pyrelands_site_1_417df172fdb5_v030t17 (tile 190), built on the 17-mod tier of its checks, gate B CLEAN (evidence/gateB_v030t17.log)"}


def row_of(s):
    tid, lab = s["test"], s["label"]
    cmd = T[tid]["command"]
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
        for j in s.get("judges", []):      # a scene's visual clause: the blind judge's answer file (evidence/judges/)
            ok = re.search(j["want"], open(os.path.join(E, j["file"]), errors="replace").read()) is not None
            cs = [c for c in cs if c["name"] != j.get("replaces")] + [
                {"name": "judge:" + j["file"], "verdict": "PASS" if ok else "FAIL", "evidenceFull": j["want"]}]
        vs = [c["verdict"] for c in cs]
        v = "FAIL" if "FAIL" in vs else "PASS" if vs and all(x == "PASS" for x in vs) else "UNMEASURED"
        det = "; ".join("%s %s%s" % (c["name"], c["verdict"], "" if c["verdict"] == "PASS" else ": " + str(c.get("evidenceFull"))[:160])
                        for c in cs)
    outcome = s.get("outcome") or OUT.get(v, "COULD NOT LOOK")
    row = {"test": tid, "verdict": v, "outcome": outcome, "spoiled_by": s.get("spoiled_by"), "forbidden": s.get("forbidden", []),
           "site_checked": s.get("site_checked", True), "game": "archmagi", "command": cmd,
           "evidence": os.path.join(REL, os.path.relpath(p, VD)), "held": s.get("held", HELD), "detail": det, "run": lab,
           "by": "visit_1/scripts/rows.py", "site": SITES[s.get("site", "fixture")]}
    for k in ("class", "note", "repair", "mod_fix", "unrepaired", "owner", "unfixed", "filed", "classed", "judges",
              "builder_repaired", "repair_commit"):
        if s.get(k):
            row[k] = s[k]
    if row["outcome"] not in ("SUCCESS", "MOD FAILURE"):
        row["verdict"] = "UNMEASURED"
    if row["outcome"] == "MOD FAILURE":
        row["verdict"] = "FAIL"; row.setdefault("class", "MOD")
    if row["outcome"] == "SUCCESS" and v != "PASS":
        raise SystemExit("%s %s: outcome SUCCESS on a %s reading" % (tid, lab, v))
    return row


def main():
    rp = os.path.join(VD, "rows.jsonl")
    done = set((r.get("test"), r.get("run")) for r in (json.loads(l) for l in open(rp) if l.strip()) if r.get("by") == "visit_1/scripts/rows.py") if os.path.exists(rp) else set()
    for s in SPEC:
        if (s["test"], s["label"]) in done:
            continue
        row = row_of(s)
        print("%-32s %-16s %-10s %s" % (row["test"], row["run"], row["verdict"], row["outcome"]))
        if "--dry" in sys.argv:
            continue
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(row, f)
        ident = open(os.path.join(E, s["identity"])).read().strip() if s.get("identity") else IDENT
        r = subprocess.run([sys.executable, os.path.join(ROOT, "src/RimMandrake/rimflow/maturation.py"), "visit-row", "Pyrelands",
                            "--visit", "1", "--row", f.name, "--identity", ident], cwd=ROOT, capture_output=True, text=True)
        os.unlink(f.name)
        if r.returncode != 0:
            raise SystemExit("visit-row refused %s %s: %s %s" % (row["test"], lab_of(s), r.stdout[-400:], r.stderr[-400:]))


def lab_of(s):
    return s["label"]


main()
