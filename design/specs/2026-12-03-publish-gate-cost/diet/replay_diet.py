"""Replay the 35 newest wide publishes (both machines' door records; wide: the lane, and at least SMALL_LANE_MAX
selected pipeline tests in the record) through today's door selector.

Item RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED. A selection replay: it runs publish.pipeline_delta (the
selector of every publish since B1) on each recorded delta, with this tree's registry (pipeline_tests.d) and a read
store, and costs each selected test at its measured median seconds on Archmagi's door record (or an override file of
seconds measured after a speed-up). It measures which tests a publish selects, not wall time under load.

usage: replay_diet.py --records A.jsonl [B.jsonl ...] [--store DIR ...] [--seconds over.json] [--n 35] [--json out]
                      [--pin starts.json]
  --store: read stores, searched in order (an overlay store of fresh records first, the machine's store last).
"""
import argparse, collections, fnmatch, gzip, json, os, statistics, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.abspath(os.path.join(HERE, "../../../.."))
sys.path.insert(0, os.path.join(TOP, "src/RimMandrake/Utils"))
import publish  # noqa: E402
import door_reads as DR  # noqa: E402


def load(paths):
    rows = []
    for p in paths:
        for line in (gzip.open(p, "rt", encoding="utf-8") if p.endswith(".gz") else open(p, encoding="utf-8")):
            if line.strip():
                r = json.loads(line)
                r["_m"] = os.path.basename(p)
                rows.append(r)
    return rows


def listed_of(r):
    b, c = r.get("base"), r.get("candidate")
    if not (b and c):
        return None
    x = subprocess.run(["git", "-C", TOP, "diff", "--no-renames", "--name-status", "-z", b, c],
                       capture_output=True, text=True)
    if x.returncode:
        return None
    f = x.stdout.split("\0")
    return {f[i + 1] for i in range(0, len(f) - 1, 2) if f[i] in ("A", "D", "T")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--records", nargs="+", required=True)
    ap.add_argument("--store", nargs="+", default=[os.path.join(publish.RM_ROOT, publish.DOOR_READS)])
    ap.add_argument("--seconds")
    ap.add_argument("--n", type=int, default=35)
    ap.add_argument("--json")
    ap.add_argument("--pin", help="a file of publish start times: replay exactly these (written when absent)")
    a = ap.parse_args()
    rows = load(a.records)
    secs = collections.defaultdict(list)
    for r in rows:
        if r["_m"] != os.path.basename(a.records[0]):
            continue                       # seconds from the first record (Archmagi) only: one machine's clock
        for c in r.get("checks") or []:
            if c.get("kind") == "pipeline check" and not c.get("rc"):
                secs[c["test"]].append(c["s"])
    med = {t: statistics.median(v) for t, v in secs.items()}
    if a.seconds:
        med.update(json.load(open(a.seconds)))
    wide = sorted((r for r in rows if r.get("lane") == "wide" and r.get("changed_paths")
                   and len(r.get("pipeline_selected") or {}) >= publish.SMALL_LANE_MAX), key=lambda r: r["start"])
    wide = wide[-a.n:]
    if a.pin and os.path.exists(a.pin):
        want = set(json.load(open(a.pin)))
        wide = [r for r in sorted(rows, key=lambda r: r["start"]) if r["start"] in want and r.get("changed_paths")]
    elif a.pin:
        json.dump([r["start"] for r in wide], open(a.pin, "w"), indent=0)
    cfg = publish.pipeline_cfg(TOP)
    tests = publish.pipeline_selection(TOP, None, cfg)
    real_obs = DR.observed_input

    def observed(store, test, paths, names):          # search each store in order; the first with a record decides
        for s in a.store:
            if any(True for _ in DR._documents(s, test)):
                return real_obs(s, test, paths, names)
        return None
    DR.observed_input = observed
    unknown = set()
    counts, costs, per = [], [], []
    for r in wide:
        sel = [c["test"] for c, _ in publish.pipeline_delta(a.store[-1], tests, r["changed_paths"], listed_of(r), {},
                                                             TOP)]
        cost = 0.0
        for t in sel:
            if t in med:
                cost += med[t]
            else:
                unknown.add(t)
        counts.append(len(sel))
        costs.append(cost)
        per.append({"start": r["start"], "m": r["_m"], "recorded": len(r.get("pipeline_selected") or {}),
                    "selected": len(sel), "test_s": round(cost, 1), "tests": sel})
    print("replayed %d wide publishes (%s .. %s), registry %d tests" % (len(wide), wide[0]["start"], wide[-1]["start"],
                                                                       len(tests)))
    print("recorded selection median: %s" % statistics.median(p["recorded"] for p in per))
    print("MEDIAN tests selected: %s   MEDIAN test-seconds: %.0f   (sum over 35: %.0f s)" % (
        statistics.median(counts), statistics.median(costs), sum(costs)))
    if unknown:
        print("no measured seconds (costed 0): %d tests" % len(unknown))
    if a.json:
        json.dump({"median_selected": statistics.median(counts), "median_test_s": statistics.median(costs),
                   "per": per, "seconds": med}, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
