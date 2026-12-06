#!/usr/bin/env python3
"""Plant each fault of planted_faults.json in turn, run the offline suites and lane 1, restore byte for byte.
    python3 plant_faults.py --baseline                 fresh planted_results.jsonl with the unplanted baseline row
    python3 plant_faults.py --ids A,B,...|--from N --to M   append one row per fault (index range into the list)
    python3 plant_faults.py --finish                   append {"tree_clean_after": ...} (git diff --quiet -- src/RimMandrake/Pyrelands)
A fault is CAUGHT only when it makes a new failing row: a suite red that is green on the baseline, or a lane-1 row FAIL that is
not FAIL on the baseline. A non-zero rc alone never counts. Suites: the offline deciders of the three offline bars, T_FRONT_ACROSS_WIND_OFFLINE, T_SMOKE_WEATHER_ACCEPT and T_FH_LETTER;
T_DEFS_OFFLINE (~140 s) only for faults that name inv_art_and_text. Builds go to WINBUILD_ROOT (default the private
/mnt/d/ClaudeWork/rimmandrake/scratch/pyrelands_blind_c1_mut/). The original bytes are restored on SIGTERM, SIGINT and SIGHUP."""
import argparse, json, os, signal, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
OUT = os.path.join(HERE, "planted_results.jsonl")
LANE1 = os.path.join(HERE, "..", "lane1", "run_lane1.py")
SUITES = [
    ("T_SETTINGS_SWEEP_OFFLINE", "python3 src/RimMandrake/Pyrelands/selftest_pyrelands_settings_sweep.py"),
    ("T_SETTINGS_SCREENS", "python3 src/RimMandrake/Utils/selftest_settings_screens.py --mod Pyrelands"),
    ("T_SITE", "python3 src/RimMandrake/Pyrelands/selftest_pyrelands_site.py"),
    ("T_CONDITIONS_NOT_BIOME_OFFLINE", "python3 src/RimMandrake/Pyrelands/selftest_pyrelands_conditions_not_biome.py"),
    ("T_FRONT_ACROSS_WIND_OFFLINE", "python3 src/RimMandrake/Pyrelands/selftest_pyrelands_front_across_wind.py"),
    ("T_SMOKE_WEATHER_ACCEPT", "python3 src/RimMandrake/rimflow/acceptance/pyre_smoke_weather_accept.py"),
    ("T_FH_LETTER", "python3 src/RimMandrake/Pyrelands/selftest_pyrelands_firehawk_letter.py"),
]
# T_DEFS_OFFLINE (inv_art_and_text's decider) takes ~140 s: it runs for the faults that name inv_art_and_text, and on the baseline.
LINT = ("T_DEFS_OFFLINE", "python3 src/RimMandrake/Pyrelands/selftest_pyrelands_defs_offline.py")
ENV = dict(os.environ); ENV.setdefault("WINBUILD_ROOT", "/mnt/d/ClaudeWork/rimmandrake/scratch/pyrelands_blind_c1_mut/")
ENV["LANE1_STAGE"] = "/mnt/d/ClaudeWork/rimmandrake/scratch/pyrelands_blind_c1_mut_lane1"
_restore = {}


def restore(*_):
    for path, data in _restore.items():
        with open(path, "wb") as f:
            f.write(data)
    _restore.clear()


def on_signal(sig, _frame):
    restore()
    sys.exit(128 + sig)


for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
    signal.signal(s, on_signal)


def last(txt):
    ls = [l for l in (txt or "").splitlines() if l.strip()]
    return ls[-1].strip()[:240] if ls else ""


def run_suites(lint):
    res = {}
    for name, cmd in SUITES + ([LINT] if lint else []):
        try:
            p = subprocess.run(cmd, shell=True, cwd=REPO, capture_output=True, text=True, timeout=520, env=ENV)
            res[name] = {"rc": p.returncode, "last": last(p.stdout) or last(p.stderr)}
        except subprocess.TimeoutExpired:
            res[name] = {"rc": -9, "last": "TIMEOUT 520 s"}
    rows_path = os.path.join("/tmp", "pyrelands_c1_mut_lane1_%d.jsonl" % os.getpid())
    p = subprocess.run([sys.executable, LANE1, "--out", rows_path], cwd=REPO, capture_output=True, text=True, timeout=400, env=ENV)
    fails = []
    if os.path.exists(rows_path):
        fails = [json.loads(l)["id"] for l in open(rows_path) if l.strip() and json.loads(l)["verdict"] == "FAIL"]
        os.remove(rows_path)
    res["LANE1"] = {"rc": p.returncode, "fail_rows": fails, "last": last(p.stdout) or last(p.stderr)}
    return res


def baseline():
    rows = [json.loads(l) for l in open(OUT)] if os.path.exists(OUT) else []
    return next(r for r in rows if r.get("baseline"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", action="store_true"); ap.add_argument("--finish", action="store_true")
    ap.add_argument("--ids", default=""); ap.add_argument("--from", dest="lo", type=int, default=None); ap.add_argument("--to", dest="hi", type=int, default=None)
    a = ap.parse_args()
    faults = json.load(open(os.path.join(HERE, "planted_faults.json")))["faults"]
    if a.baseline:
        res = run_suites(lint=True)
        with open(OUT, "w") as f:
            f.write(json.dumps({"baseline": True, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "suites": res}) + "\n")
        print("BASELINE", {k: v["rc"] for k, v in res.items()}, "lane1 FAIL rows", res["LANE1"]["fail_rows"])
        return
    if a.finish:
        clean = subprocess.run(["git", "diff", "--quiet", "--", "src/RimMandrake/Pyrelands"], cwd=REPO).returncode == 0
        with open(OUT, "a") as f:
            f.write(json.dumps({"tree_clean_after": clean}) + "\n")
        print("tree_clean_after", clean)
        sys.exit(0 if clean else 1)
    base = baseline()["suites"]
    pick = [f for i, f in enumerate(faults) if (a.ids and f["id"] in a.ids.split(",")) or
            (a.lo is not None and a.lo <= i <= (a.hi if a.hi is not None else len(faults)))]
    for fault in pick:
        path = os.path.join(REPO, fault["file"])
        data = open(path, "rb").read(); text = data.decode("utf-8")
        n = text.count(fault["old"])
        if n != 1:
            row = {"fault": fault["id"], "planted": False, "why": "anchor occurs %d times" % n}
        else:
            _restore[path] = data
            try:
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(text.replace(fault["old"], fault["new"]))
                res = run_suites(lint="inv_art_and_text" in fault["bars"])
            finally:
                restore()
            red = [k for k, v in res.items() if k != "LANE1" and v["rc"] != 0 and base.get(k, {}).get("rc") == 0]
            new_rows = [r for r in res["LANE1"]["fail_rows"] if r not in base["LANE1"]["fail_rows"]]
            row = {"fault": fault["id"], "file": fault["file"], "bars": fault["bars"], "planted": True,
                   "caught": bool(red or new_rows), "red_suites": red, "lane1_new_fail_rows": new_rows,
                   "lasts": {k: res[k]["last"] for k in red}}
        with open(OUT, "a") as f:
            f.write(json.dumps(row) + "\n")
        print(row["fault"], "CAUGHT" if row.get("caught") else ("SURVIVED" if row.get("planted") else "NOT PLANTED"),
              row.get("red_suites", ""), row.get("lane1_new_fail_rows", ""), flush=True)
    sys.exit(0 if subprocess.run(["git", "diff", "--quiet", "--", "src/RimMandrake/Pyrelands"], cwd=REPO).returncode == 0 else 3)


main()
