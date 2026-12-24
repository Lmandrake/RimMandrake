#!/usr/bin/env python3
"""join.py DIR [--until EPOCH] [--json OUT]: how each game hold of the last 24 h was used.

DIR holds <Game>.holds (the lock's holds.jsonl), <Game>.vm (`telemetry query` of the bridge calls in each minute, the
status poll left out) and g.jsonl / a.jsonl (extract.py on Guardian and on Archmagi).

A stretch is SILENT when more than 5 minutes pass with no bridge call (clipped to the hold). Every silent minute gets one
cause, from what the holder's own transcripts were doing in that minute, the first that is true:
  hung     the same step, after its first 10 minutes: a start that did not come up (a good one took 46 to 300 s)
  load     a deploy or a start of the game ran (deploy.sh, fresh.sh, game.sh up, rw_game.sh up, game_instance launch, up.sh, re.sh)
  build    a compile ran
  script   a python/bash step of the run's own ran (offline tests, picture work, a script waiting on something)
  helper   a helper agent of the run was at work and the run itself was not
  code     the run read, wrote or thought (records in its transcript within 3 minutes, none of the above)
  nobody   no record of any transcript of the run within 3 minutes: it slept, waited, or had ended
"""
import argparse
import bisect
import calendar
import collections
import glob
import json
import os
import re
import time

ap = argparse.ArgumentParser(description="how each game hold of the last 24 h was used")
ap.add_argument("dir")
ap.add_argument("--until", type=float, default=time.time())
ap.add_argument("--json")
ARGS = ap.parse_args()
D, UNTIL = ARGS.dir, ARGS.until
SINCE = UNTIL - 86400
SILENT_MIN = 5
GAMES = ("ArchBig", "ArchSmall", "Steve1", "Steve2", "Steve3", "Steve4")
LOAD = re.compile(r"deploy\.sh|fresh\.sh|game\.sh[\"' ]+up|rw_game\.sh[\"' ]+up|game_instance\.py[\"' ]+launch|\bup\.sh|\bre\.sh|launch_ready|modset_builder")
BUILD = re.compile(r"build\.sh|winbuild|dotnet|msbuild|\bcsc\b")
HUNG_S = 600
CAUSES = ("hung", "load", "build", "script", "helper", "code", "nobody")


def ep(s):
    return calendar.timegm(time.strptime(s, "%Y-%m-%dT%H:%M:%SZ"))


def holds(game):
    out, cur = [], None
    for ln in open(os.path.join(D, game + ".holds"), encoding="utf-8"):
        r = json.loads(ln)
        t = ep(r["at"])
        if cur:                                   # a take over a hold whose holder was gone ends that hold there
            out.append((cur[0], t, cur[1], r["event"] == "release"))
            cur = None
        if r["event"] == "take":
            cur = (t, r.get("purpose") or "?")
    if cur:
        out.append((cur[0], UNTIL, cur[1], None))
    return [(max(a, SINCE), min(b, UNTIL), p, rel, a) for a, b, p, rel in out if b > SINCE and a < UNTIL]


def calls(game):
    """-> the epoch minutes that hold at least one bridge call. The sample at 12:05 counts the minute that ends there."""
    out = set()
    for ln in open(os.path.join(D, game + ".vm"), encoding="utf-8"):
        m = re.match(r"\s+(\d{4}-\d\d-\d\d \d\d:\d\d):\d\d\s+(\S+)", ln)
        if m and float(m.group(2)) > 0.5:
            out.add(int(time.mktime(time.strptime(m.group(1), "%Y-%m-%d %H:%M"))) // 60 - 1)
    return out


class Run:
    def __init__(self):
        self.say, self.sub, self.tools = [], [], []


def runs():
    by, claims = collections.defaultdict(Run), collections.defaultdict(set)
    for f in ("g.jsonl", "a.jsonl"):
        for ln in open(os.path.join(D, f), encoding="utf-8"):
            r = json.loads(ln)
            slug = r["s"].split("/")[0]
            sub = "/subagents/" in r["s"]
            run = by[slug]
            if "say" in r:
                (run.sub if sub else run.say).extend(r["say"])
            else:
                if not sub:
                    run.tools.append((r["t0"], r["t1"], r["n"], r["c"]))
                for m in re.finditer(r"Nomad fix lander: (\w+)", r["c"]):
                    if "LANDER" in slug:
                        claims[m.group(1)].add(slug)
    for r in by.values():
        r.say.sort()
        r.sub.sort()
        r.tools.sort(key=lambda x: x[0])
    return by, claims


def near(ts, t, s):
    i = bisect.bisect_left(ts, t - s)
    return i < len(ts) and ts[i] <= t + s


def holder_runs(purpose, by, claims):
    m = re.search(r"Nomad fix lander: (\w+)", purpose)
    if m:
        got = set(claims.get(m.group(1), ()))
        up = m.group(1).upper()
        return got | {s for s in by if "LANDER" in s and up in s.replace("-", "")}
    m = re.match(r"SOLO: (\w+)", purpose)
    if m:
        mod = m.group(1)
        rx = re.compile(r"hansolo-runs-%s(Review\w+)?-\d{8}T" % re.escape(mod))
        return {s for s in by if rx.search(s)}
    return set()


def cause(t, rs):
    """The cause of the minute at epoch t from the runs rs."""
    now, helper = set(), False
    for r in rs:
        for t0, t1, n, c in r.tools:
            if t0 > t + 30:
                break
            if (t1 or t0 + 60) < t - 30:
                continue
            if n == "Bash":
                now.add(("hung" if t - t0 > HUNG_S else "load") if LOAD.search(c) else "build" if BUILD.search(c) else
                        "script" if re.search(r"python|\bsleep\b|\.sh\b|\.py\b", c) and (t1 or t0) - t0 > 45 else "code")
        helper = helper or near(r.sub, t, 180)
    for k in ("hung", "load", "build", "script"):
        if k in now:
            return k
    if "code" in now or any(near(r.say, t, 60) for r in rs):
        return "code"
    if helper:
        return "helper"
    return "code" if any(near(r.say, t, 180) for r in rs) else "nobody"


def kind(p):
    if "lander" in p:
        return "lander"
    if re.search(r"Review0\d\d|review 0\d\d|[Rr]eview:", p):
        return "review"
    return "builder" if p.startswith("SOLO") else "other"


def main():
    by, claims = runs()
    rows = []
    for g in GAMES:
        busy = calls(g)
        for a, b, p, rel, real in holds(g):
            slugs = holder_runs(p, by, claims)
            rs = [by[s] for s in slugs]
            mins = list(range(int(a // 60), int(b // 60)))
            c, silent, first, i = collections.Counter(), 0, None, 0
            longest = 0
            while i < len(mins):
                if mins[i] in busy:
                    first = first if first is not None else i
                    i += 1
                    continue
                j = i
                while j < len(mins) and mins[j] not in busy:
                    j += 1
                longest = max(longest, j - i)
                if j - i > SILENT_MIN:
                    silent += j - i
                    for m in mins[i:j]:
                        c[cause(m * 60 + 30, rs) if rs else "unmatched"] += 1
                i = j
            rows.append({"game": g, "start": time.strftime("%m-%d %H:%M", time.localtime(real)), "min": len(mins),
                         "silent": silent, "longest": longest, "first_call": first, "kind": kind(p), "released": rel,
                         "causes": dict(c), "runs": len(slugs), "purpose": p})
    if ARGS.json:
        with open(ARGS.json, "w", encoding="utf-8") as fh:
            json.dump(rows, fh, indent=0)
    names = CAUSES + ("unmatched",)

    def table(title, key):
        print("\n%-10s %5s %6s %6s %5s  %s" % (title, "holds", "held", "silent", "%", " ".join("%9s" % n for n in names)))
        agg = collections.OrderedDict()
        for r in rows + [None]:
            for k in ([key(r)] if r else []) + (["ALL"] if r else []):
                x = agg.setdefault(k, [0, 0, 0, collections.Counter()])
                x[0] += 1
                x[1] += r["min"]
                x[2] += r["silent"]
                x[3].update(r["causes"])
        for k, x in sorted(agg.items(), key=lambda kv: (kv[0] == "ALL", kv[0])):
            print("%-10s %5d %6d %6d %4.0f%%  %s" % (k, x[0], x[1], x[2], 100.0 * x[2] / max(1, x[1]),
                                                    " ".join("%9d" % x[3][n] for n in names)))
    table("game", lambda r: r["game"])
    table("kind", lambda r: r["kind"])
    over = [(r["min"], r["min"] - int(m.group(1))) for r in rows for m in [re.search(r"(\d+) min", r["purpose"])] if m]
    print("\nholds that asked for a time in their purpose: %d; %d held past it, %d minutes in all" % (
        len(over), sum(o > 0 for _m, o in over), sum(o for _m, o in over if o > 0)))
    print("\nthe 25 holds with the most silent minutes")
    for r in sorted(rows, key=lambda r: -r["silent"])[:25]:
        print("%-9s %s %4d min, silent %4d (longest %3d), first call at %s  %-7s %s  %s" % (
            r["game"], r["start"], r["min"], r["silent"], r["longest"], r["first_call"], r["kind"],
            ",".join("%s %d" % kv for kv in sorted(r["causes"].items(), key=lambda kv: -kv[1])), r["purpose"][:90]))


if __name__ == "__main__":
    main()
