#!/usr/bin/env python3
"""Pyrelands 0.3.0 visit 6: each row of scripts/rows_spec.json -> one row through `maturation.py visit-row` (which stamps `at`).
The verdict is the run's own component verdicts (filtered to the check's chains, then to `components` when named), never typed;
an outcome other than SUCCESS / MOD FAILURE writes UNMEASURED. A spec row already written (its `run` in rows.jsonl) is skipped.
python3 rows.py [--dry]"""
import json, os, re, subprocess, sys, tempfile

H = os.path.dirname(os.path.abspath(__file__))
VD = os.path.dirname(H)
E = os.path.join(VD, "evidence")
ROOT = os.path.normpath(os.path.join(VD, *[".."] * 6))
REL = os.path.relpath(VD, ROOT)
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "rimflow"))
import refusal_grounds as RG  # noqa: E402
_TT = json.load(open(os.path.join(ROOT, "design/concepts/Pyrelands/version/test_table.json")))
T, BARS = _TT["tests"], _TT["bars"]
LEAVES = {l["id"]: l.get("experience") for l in json.load(open(os.path.join(ROOT, "design/concepts/Pyrelands/tree.json")))["leaves"]}
INVENTORY = {i["id"]: i.get("what") for i in json.load(open(os.path.join(ROOT, "design/concepts/Pyrelands/record.json")))["inventory"]}
SPEC = json.load(open(os.path.join(H, "rows_spec.json")))
IDENT = open(os.path.join(E, "identity_pyrelands.json")).read().strip()
HELD = [
    "weather: Clear locked at the site's start",
    "storyteller quiet, incident queue cleared",
    "fireClockEnabled held off for the reload's 1,500 settle ticks only (northstar_site.settle_site, 5826c85823)",
]
OUT = {"PASS": "SUCCESS", "FAIL": "MOD FAILURE"}
SITES = {
    "registered": "NS_Pyrelands_site_1_417df172fdb5_v030 (tile 4326, test_site_saves pyrelands; Steve3 copy), reloaded before every scene and gate B CLEAN this visit (evidence/gateB_v030.json)",
}


def bar_text(tid):
    """The wording of the locked bars that test `tid` decides: a tree.json leaf's `experience`, else a record.json
    inventory item's `what`. A test's own `observes` is a description of the check, never the bar's words. With no
    bar text found the sentinel is returned, so that no BAR quote checks out (the NO reads NOTE) and a PLAYER NO still stands."""
    ids = [b["id"] for b in BARS if tid in b.get("decides", [])]
    words = []
    for i in ids:
        w = LEAVES.get(i) or INVENTORY.get(i)
        if w:
            words.append(str(w))
    return " ".join(words) or "no bar text found for test %s" % tid


def read_judge(tid, j):
    """One judge answer file (j["file"] under evidence/, or an absolute path) read against the wanted reply -> RG.read_text's dict."""
    return RG.read_text(open(os.path.join(E, j["file"]), errors="replace").read(), j["want"], bar_text(tid))


def row_of(s):
    tid, lab = s["test"], s["label"]
    cmd = T[tid]["command"]
    p = os.path.join(E, s.get("file") or ("pv1_%s.json" % lab))
    m = re.search(r"--chains (\S+)", cmd)
    ch = m.group(1).split(",")
    cs = [c for c in json.load(open(p))["components"] if c.get("chain") in ch and not str(c.get("name")).startswith("skipped")]
    if s.get("components"):
        cs = [c for c in cs if c["name"] in s["components"]]
    for j in s.get("judges", []):
        # A NO stands only with its grounds (refusal_grounds.read_text): the bar's words or a fault a player minds. A
        # NOTE decides nothing: it stays in the detail; a NOTE in place of an UNDECIDED component leaves it UNMEASURED.
        got = read_judge(tid, j)
        v = got["verdict"]
        if v == "NOTE" and j.get("replaces"):
            v = "UNMEASURED"
        cs = [c for c in cs if c["name"] != j.get("replaces")] + [
            {"name": "judge:" + j["file"], "verdict": v, "evidenceFull": "%s (%s)" % (j["want"], got["why"])}
        ]
    vs = [c["verdict"] for c in cs if c["verdict"] != "NOTE"]
    v = "FAIL" if "FAIL" in vs else "PASS" if vs and all(x == "PASS" for x in vs) else "UNMEASURED"
    det = "; ".join(
        "%s %s%s" % (c["name"], c["verdict"], "" if c["verdict"] == "PASS" else ": " + str(c.get("evidenceFull"))[:160])
        for c in cs
    )
    outcome = s.get("outcome") or OUT.get(v, "COULD NOT LOOK")
    row = {
        "test": tid,
        "verdict": v,
        "outcome": outcome,
        "spoiled_by": s.get("spoiled_by"),
        "forbidden": s.get("forbidden", []),
        "site_checked": s.get("site_checked", True),
        "game": s.get("game", "stevedesktop"),
        "command": cmd,
        "evidence": os.path.join(REL, os.path.relpath(p, VD)),
        "held": s.get("held", HELD),
        "detail": det,
        "run": lab,
        "by": "visit_6/scripts/rows.py",
        "site": SITES[s.get("site", "registered")],
    }
    for k in ("class", "note", "repair", "mod_fix", "unrepaired", "owner", "unfixed", "filed", "classed", "judges",
              "builder_repaired", "repair_commit"):
        if s.get(k):
            row[k] = s[k]
    if row["outcome"] not in ("SUCCESS", "MOD FAILURE"):
        row["verdict"] = "UNMEASURED"
    if row["outcome"] == "MOD FAILURE":
        row["verdict"] = "FAIL"
        row.setdefault("class", "MOD")
    if row["outcome"] == "SUCCESS" and v != "PASS":
        raise SystemExit("%s %s: outcome SUCCESS on a %s reading" % (tid, lab, v))
    return row


def main():
    rp = os.path.join(VD, "rows.jsonl")
    done = (
        set(
            (r.get("test"), r.get("run"))
            for r in (json.loads(l) for l in open(rp) if l.strip())
            if r.get("by") == "visit_6/scripts/rows.py"
        )
        if os.path.exists(rp)
        else set()
    )
    for s in SPEC:
        if (s["test"], s["label"]) in done:
            continue
        row = row_of(s)
        print("%-32s %-18s %-10s %s" % (row["test"], row["run"], row["verdict"], row["outcome"]))
        if "--dry" in sys.argv:
            continue
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            json.dump(row, f)
        ident = open(os.path.join(E, s["identity"])).read().strip() if s.get("identity") else IDENT
        r = subprocess.run(
            [sys.executable, os.path.join(ROOT, "src/RimMandrake/rimflow/maturation.py"), "visit-row", "Pyrelands",
             "--visit", "6", "--row", f.name, "--identity", ident],
            cwd=ROOT, capture_output=True, text=True,
        )
        os.unlink(f.name)
        if r.returncode != 0:
            raise SystemExit("visit-row refused %s %s: %s %s" % (row["test"], s["label"], r.stdout[-400:], r.stderr[-400:]))


if __name__ == "__main__":
    main()
