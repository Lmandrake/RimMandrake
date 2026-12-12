#!/usr/bin/env python3
"""Census of the Gemini (agy) level as Augur published it: the numbers of
design/RimMandrake/gemini_level_reading_diagnosis_2026-12-11.md, measured again from Augur's saved samples.

    python3 src/RimMandrake/Utils/agy_level_census.py [--hours 140] [--samples DIR]

Reads Augur's one-a-minute samples (snap-YYYY-MM-DD.jsonl, block fleet.antigravity) over the last --hours before the
newest sample. Prints, each line labelled: the minutes with no Gemini block and why, the age of the weekly reading,
the gap between measurements, the minutes the plan had no usable level under the old rules (900 s, no hold) and the
new ones (gemini_lane.AGY_READING_MAX_AGE_S, last reading held), the two sources' agreement, the fastest falls, the
five-hour pool's lowest level, and the reset of a pool at 100%. Changes nothing. A census with no samples in the window
says COULD NOT LOOK and exits 2."""
import argparse
import bisect
import collections
from datetime import datetime
import glob
import json
import os
from pathlib import Path
import statistics as st
import sys
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "rimflow"))
PT = ZoneInfo("America/Los_Angeles")
OLD_LIMIT_S = 900.0         # augur_snapshot.DEFAULT_MAX_AGE_S, the limit the plan used before 2026-12-11


def t(x):
    return datetime.fromtimestamp(x, PT).strftime("%m-%d %H:%M %Z")


def q(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * len(xs)))]


def default_samples():
    import gemini_lane as GL
    return Path(GL.augur_snapshot_path()).parent.parent / "samples"


def load(samples, hours):
    recs = []
    for f in sorted(glob.glob(os.path.join(str(samples), "snap-*.jsonl"))):
        with open(f, encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                try:
                    d = json.loads(ln)
                except ValueError:
                    continue
                w = d.get("written_at")
                if not isinstance(w, (int, float)):
                    continue
                ag = (d.get("fleet") or {}).get("antigravity")
                rec = {"w": w, "pid": (d.get("producer") or {}).get("pid")}
                if not isinstance(ag, dict):
                    rec["unk"] = "no block"
                elif ag.get("unknown"):
                    rec["unk"] = str(ag["unknown"])
                for r in (ag or {}).get("rows") or []:
                    if not isinstance(r, dict) or not isinstance(r.get("pool"), str):
                        continue
                    k = ("g" if r["pool"].startswith("Gemini") else "c") + ("w" if r.get("window") == "Weekly" else "5")
                    rec[k] = (r.get("left_pct"), r.get("measured_at"), r.get("resets_at"), r.get("source"))
                recs.append(rec)
    recs.sort(key=lambda r: r["w"])
    if not recs:
        return []
    end = recs[-1]["w"]
    return [r for r in recs if r["w"] >= end - hours * 3600]


def episodes(flags):
    n, prev = 0, False
    for f in flags:
        n += f and not prev
        prev = f
    return n


def measurements(R, key):
    m = {}
    for r in R:
        v = r.get(key)
        if v and isinstance(v[1], (int, float)):
            m.setdefault(v[1], (v, r["w"]))
    return sorted(m.items())


def main(argv=None):
    import gemini_lane as GL
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--hours", type=float, default=140.0)
    ap.add_argument("--samples", default=None)
    a = ap.parse_args(argv)
    samples = a.samples or default_samples()
    R = load(samples, a.hours)
    if not R:
        print("COULD NOT LOOK: no Augur samples in %s" % samples)
        return 2
    n = len(R)
    print("window: %s .. %s, %d samples (one a minute), from %s" % (t(R[0]["w"]), t(R[-1]["w"]), n, samples))
    nob = [r for r in R if "gw" not in r]
    print("no Gemini weekly row: %d minutes (%.1f%%), %d episodes, causes %s" % (
        len(nob), 100.0 * len(nob) / n, episodes(["gw" not in r for r in R]),
        dict(collections.Counter(r.get("unk", "rows without a weekly row") for r in nob))))
    # what came just before each no-row episode: a statusline row at the tap's 900 s limit, or a daemon restart
    pre = collections.Counter()
    for i, r in enumerate(R):
        if "gw" not in r and i and "gw" in R[i - 1]:
            b = R[i - 1]
            pre["restart" if b["pid"] != r["pid"] else "%s row %d-%d s old" % (
                b["gw"][3], (r["w"] - b["gw"][1]) // 60 * 60, (r["w"] - b["gw"][1]) // 60 * 60 + 60)] += 1
        elif "gw" not in r and i and "gw" not in R[i - 1] and R[i - 1]["pid"] != r["pid"]:
            pre["restart"] += 1
    print("  the row before each episode: %s" % dict(pre.most_common(6)))
    ages = [r["w"] - r["gw"][1] for r in R if "gw" in r and isinstance(r["gw"][1], (int, float))]
    if ages:
        print("age of the weekly row in the snapshot: median %.0f s, p90 %.0f s, max %.0f s" % (
            st.median(ages), q(ages, .9), max(ages)))
    else:
        print("age of the weekly row in the snapshot: unavailable")
    M = measurements(R, "gw")
    gaps = [b[0] - a_[0] for a_, b in zip(M, M[1:])]
    lag = [v[1] - k for k, v in M]
    gap_stats = ("median %.0f s, p90 %.0f s, max %.0f s" % (st.median(gaps), q(gaps, .9), max(gaps))
                 if gaps else "unavailable")
    lag_stats = "median %.0f s after it was taken" % st.median(lag) if lag else "unavailable"
    print("distinct measurements: %d %s; gap between them %s; first seen in a sample %s" % (
        len(M), dict(collections.Counter(v[0][3] for _, v in M)), gap_stats, lag_stats))
    old = [("gw" not in r) or (r["w"] - r["gw"][1] > OLD_LIMIT_S) for r in R]
    last, new, held = None, [], []
    for r in R:
        if "gw" in r:
            last = r["gw"][1]
        elif last is not None:
            held.append(r["w"] - last)
        new.append(last is None or r["w"] - last > GL.AGY_READING_MAX_AGE_S)
    print("no usable level, old rules (%.0f s, no hold): %d minutes (%.1f%%), %d episodes" % (
        OLD_LIMIT_S, sum(old), 100.0 * sum(old) / n, episodes(old)))
    print("no usable level, new rules (%d s, the last reading held): %d minutes, %d episodes; a held reading's age "
          "median %s s, max %s s" % (GL.AGY_READING_MAX_AGE_S, sum(new), episodes(new),
                                     "%.0f" % st.median(held) if held else "-", "%.0f" % max(held) if held else "-"))
    us = [(k, v[0][0]) for k, v in M if v[0][3] == "agy-usage"]
    uk = [u[0] for u in us]
    diffs, above = [], 0
    for k, v in M:
        if v[0][3] != "statusline" or not us:
            continue
        i = bisect.bisect_left(uk, k)
        near = min((us[j] for j in (i - 1, i) if 0 <= j < len(us)), key=lambda u: abs(u[0] - k))
        if abs(near[0] - k) <= 1800:
            diffs.append(abs(v[0][0] - near[1]))
            above += near[0] > k and v[0][0] - near[1] > 2
    if diffs:
        print("statusline vs the nearest agy -p /usage within 30 min: %d pairs, |diff| median %.1f, p90 %.1f, max %.1f "
              "points; statusline over the next /usage by > 2 points: %d" % (
                  len(diffs), st.median(diffs), q(diffs, .9), max(diffs), above))
    whole = [v[0][0] for _, v in M if v[0][3] == "agy-usage"]
    print("agy -p /usage readings that are not whole points: %d of %d" % (sum(x != int(x) for x in whole), len(whole)))
    G = [v[0] for _, v in M]
    for win in (900, 2700, 3600):
        best, j = 0.0, 0
        for i in range(len(G)):
            while G[i][1] - G[j][1] > win:
                j += 1
            for k in range(j, i):
                same = G[i][2] and G[k][2] and abs(G[i][2] - G[k][2]) < 3600
                if same:
                    best = max(best, G[k][0] - G[i][0])
        print("fastest fall of the weekly level inside %d s: %.1f points" % (win, best))
    rises = sum(1 for a_, b in zip(G, G[1:]) if b[0] - a_[0] > 1.5 and a_[2] and b[2] and abs(a_[2] - b[2]) < 3600)
    print("rises over 1.5 points inside one week: %d" % rises)
    g5 = [v[0][0] for _, v in measurements(R, "g5")]
    if g5:
        print("Gemini five-hour pool: lowest %.1f%%, readings at 0%%: %d" % (min(g5), sum(x <= 0 for x in g5)))
    for key, name in (("cw", "Claude and GPT weekly"), ("gw", "Gemini weekly")):
        full = [v[0] for _, v in measurements(R, key) if v[0][0] is not None and v[0][0] >= 100 and v[0][2]]
        if full:
            offs = [(x[2] - x[1]) / 3600 for x in full]
            print("%s at 100%%: %d readings, reset after the reading min %.1f h, median %.1f h, max %.1f h" % (
                name, len(full), min(offs), st.median(offs), max(offs)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
