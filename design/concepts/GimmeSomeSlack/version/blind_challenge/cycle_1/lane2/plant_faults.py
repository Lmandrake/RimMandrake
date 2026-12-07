#!/usr/bin/env python3
"""Plant each fault of planted_faults.json in turn, run the suites, restore byte for byte, prove the tree clean.
    WINBUILD_ROOT=/mnt/d/ClaudeWork/rimmandrake/scratch/gimmesomeslack_blind_c1_mut/ python3 plant_faults.py [--only ID,...] [--out planted_results.jsonl]
Suites: lane1 (blind lane 1, run_lane1.py: its FAIL row ids) and aerial (the builder's offline deciders of every in-scope bar:
selftest_gimmesomeslack.py --no-export --aerial-only, the AerialSelfTest sections WireJobs, ConductiveLiquid, ZeroFourSwitches,
launch warning, fallen curve, retract, shock floor, zap, Ignition wind: its failed-check count and FAIL lines). A fault is caught
by a suite only when it makes a NEW failing row (a lane-1 FAIL id, or more failed aerial checks), never by an rc alone. The first
row is the baseline; the last is {"tree_clean_after": true|false}. SIGTERM, SIGINT and SIGHUP restore the planted file first."""
import argparse, json, os, re, signal, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
LANE1 = os.path.join(HERE, "..", "lane1", "run_lane1.py")
STAGE = "/mnt/d/ClaudeWork/rimmandrake/scratch/gimmesomeslack_blind_c1_mut"
restore = {}


def put_back(*_):
    for path, data in list(restore.items()):
        open(path, "wb").write(data)
        restore.pop(path, None)
    if _:
        sys.exit(130)


for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
    signal.signal(s, put_back)


def lane1():
    out = os.path.join(STAGE, "lane1_rows.jsonl")
    p = subprocess.run([sys.executable, LANE1, "--out", out], cwd=REPO, capture_output=True, text=True, timeout=900,
                       env=dict(os.environ, LANE1_STAGE=os.path.join(STAGE, "lane1_build")))
    rows = [json.loads(l) for l in open(out)] if os.path.exists(out) else []
    fails = sorted(r["id"] for r in rows if r["verdict"] == "FAIL")
    return dict(rc=p.returncode, fails=fails, rows=len(rows))


def aerial():
    p = subprocess.run([sys.executable, "src/RimMandrake/Utils/selftest_gimmesomeslack.py", "--no-export", "--aerial-only"], cwd=REPO,
                       capture_output=True, text=True, timeout=1500, env=dict(os.environ, WINBUILD_ROOT=os.environ.get("WINBUILD_ROOT", STAGE + "/")))
    text = p.stdout + p.stderr
    m = re.search(r"(\d+)/(\d+) checks passed", text)
    failed = (int(m.group(2)) - int(m.group(1))) if m else None
    flines = [l.strip()[:220] for l in text.splitlines() if re.match(r"\s*(FAIL|FAILED)\b", l)][:6]
    build_err = "error CS" in text
    return dict(rc=p.returncode, failed=failed, total=int(m.group(2)) if m else None, fail_lines=flines, build_error=build_err,
                last=(m.group(0) if m else text.strip().splitlines()[-1][:200] if text.strip() else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--out", default=os.path.join(HERE, "planted_results.jsonl"))
    a = ap.parse_args()
    os.makedirs(STAGE, exist_ok=True)
    faults = json.load(open(os.path.join(HERE, "planted_faults.json")))
    if a.only:
        faults = [f for f in faults if f["id"] in a.only.split(",")]
    out = open(a.out, "w")
    base = dict(id="baseline", lane1=lane1(), aerial=aerial())
    out.write(json.dumps(base) + "\n"); out.flush()
    print("baseline", base["lane1"]["fails"], base["aerial"]["last"], flush=True)
    for f in faults:
        path = os.path.join(REPO, f["file"])
        data = open(path, "rb").read()
        text = data.decode("utf-8")
        if text.count(f["old"]) != 1:
            out.write(json.dumps(dict(id=f["id"], error="old text occurs %d times" % text.count(f["old"]))) + "\n"); continue
        restore[path] = data
        try:
            open(path, "w", encoding="utf-8", newline="").write(text.replace(f["old"], f["new"]))
            l1, ae = lane1(), aerial()
        finally:
            put_back()
        new_l1 = sorted(set(l1["fails"]) - set(base["lane1"]["fails"]))
        bf = base["aerial"]["failed"] or 0
        new_ae = ae["build_error"] or (ae["failed"] is not None and ae["failed"] > bf) or (ae["failed"] is None and ae["rc"] != 0)
        row = dict(id=f["id"], bars=f["bars"], file=f["file"], lane1_new_fails=new_l1,
                   aerial=dict(failed=ae["failed"], total=ae["total"], rc=ae["rc"], fail_lines=ae["fail_lines"], build_error=ae["build_error"], last=ae["last"]),
                   caught_lane1=bool(new_l1), caught_aerial=bool(new_ae), caught=bool(new_l1) or bool(new_ae))
        out.write(json.dumps(row) + "\n"); out.flush()
        print(f["id"], "lane1", new_l1, "aerial", ae["last"], ae["fail_lines"][:1], flush=True)
    clean = subprocess.run(["git", "diff", "--quiet", "--", "src/RimMandrake/GimmeSomeSlack"], cwd=REPO).returncode == 0
    out.write(json.dumps({"tree_clean_after": clean}) + "\n")
    out.close()
    print("tree_clean_after", clean)
    sys.exit(0 if clean else 2)


main()
