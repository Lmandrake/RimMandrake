#!/usr/bin/env python3
"""Plant each fault of planted_faults.json in turn, run its deciders (their recorded test_table commands) and, for kernel
faults, blind lane 1; restore the file byte for byte; prove the tree clean at the end.
    WINBUILD_ROOT=/mnt/d/ClaudeWork/rimmandrake/scratch/flowworks_blind_c1_mut/ python3 plant_faults.py [--only ID,...]
Writes planted_results.jsonl: the baseline first, one row per fault, {"tree_clean_after": true|false} last.
A fault is caught only when a suite shows a failing row the baseline did not have (a failing case line of the C# selftest,
or a FAIL row id of lane 1), never by a non-zero rc alone. Restores on SIGTERM, SIGINT and SIGHUP."""
import argparse, json, os, re, signal, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
TABLE = os.path.join(REPO, "design/concepts/FlowWorks/version/test_table.json")
LANE1 = os.path.join(HERE, "..", "lane1", "run_lane1.py")
HANG = 3000  # hang guard: 10x the slowest recorded decider (305 s)
saved = {}


def restore(*_):
    for p, b in saved.items():
        open(p, "wb").write(b)
    saved.clear()


def bail(sig, _frm):
    restore()
    sys.exit(128 + sig)


def fails_of(name, out, rc):
    """The failing rows a run shows."""
    if name == "lane1":
        rows = [json.loads(l) for l in open(out)] if os.path.exists(out) else []
        return sorted(r["id"] for r in rows if r["verdict"] == "FAIL")
    # the C# selftest prints a line per failing case; take every line that names a failure
    f = sorted({l.strip()[:200] for l in out.splitlines() if re.search(r"\bFAIL(ED)?\b|Exception|error CS\d+", l)})
    if rc and not f:
        f = ["rc %s with no failing line" % rc]
    return f


def run_suite(name, cmd):
    if name == "lane1":
        tmp = os.path.join(HERE, ".lane1_plant.jsonl")
        p = subprocess.run([sys.executable, LANE1, "--out", tmp], cwd=REPO, capture_output=True, text=True, timeout=HANG)
        f = fails_of("lane1", tmp, p.returncode)
        os.remove(tmp)
        return p.returncode, f
    p = subprocess.run(cmd, shell=True, cwd=REPO, capture_output=True, text=True, timeout=HANG)
    return p.returncode, fails_of(name, p.stdout + "\n" + p.stderr, p.returncode)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--out", default=os.path.join(HERE, "planted_results.jsonl"))
    a = ap.parse_args()
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, bail)
    faults = json.load(open(os.path.join(HERE, "planted_faults.json")))
    if a.only:
        keep = set(a.only.split(","))
        faults = [f for f in faults if f["id"] in keep]
    tt = json.load(open(TABLE))["tests"]
    suites = sorted({d for f in faults for d in f["deciders"]}) + (["lane1"] if any(f.get("lane1") for f in faults) else [])
    out = open(a.out, "w")
    base = {}
    for s in suites:
        rc, f = run_suite(s, tt.get(s, {}).get("command"))
        base[s] = f
        print("baseline", s, rc, len(f), flush=True)
    out.write(json.dumps({"baseline": {s: {"fails": base[s]} for s in suites}}) + "\n"); out.flush()
    for f in faults:
        p = os.path.join(REPO, f["file"])
        b = open(p, "rb").read()
        txt = b.decode("utf-8")
        if txt.count(f["old"]) != 1:
            out.write(json.dumps({"fault": f["id"], "error": "old text occurs %d times" % txt.count(f["old"])}) + "\n")
            continue
        saved[p] = b
        open(p, "wb").write(txt.replace(f["old"], f["new"]).encode("utf-8"))
        res = {}
        try:
            for s in f["deciders"] + (["lane1"] if f.get("lane1") else []):
                rc, fl = run_suite(s, tt.get(s, {}).get("command"))
                new = [x for x in fl if x not in base.get(s, [])]
                res[s] = {"rc": rc, "new_fails": new[:6], "caught": bool(new)}
        finally:
            restore()
        caught = any(v["caught"] for v in res.values())
        caught_by_decider = any(v["caught"] for k, v in res.items() if k != "lane1")
        row = {"fault": f["id"], "file": f["file"], "bars": f["bars"], "suites": res, "caught": caught, "caught_by_decider": caught_by_decider}
        out.write(json.dumps(row) + "\n"); out.flush()
        print(f["id"], "caught" if caught else "SURVIVED", "decider" if caught_by_decider else "-", flush=True)
    clean = subprocess.run(["git", "diff", "--quiet", "--", "src/RimMandrake/FlowWorks"], cwd=REPO).returncode == 0
    out.write(json.dumps({"tree_clean_after": clean}) + "\n")
    out.close()
    print("tree_clean_after", clean)
    sys.exit(0 if clean else 2)


main()
