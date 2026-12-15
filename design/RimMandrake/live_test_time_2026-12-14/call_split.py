#!/usr/bin/env python3
"""Inside a live script: split each bridge client process's wall by the per-call evidence log.

  python3 call_split.py LOG [LOG...] [--top N]

LOG is rimbridge_client's evidence log (`<data root>/scratch/bridge_calls.jsonl` and its `.1`; a `start` row and an
`end` row with `ms` for every tools/call). One process is one `run` id. Its wall runs from its first call's start to
its last call's end; the bridge time is the sum of `ms`, put in rimbridge_client's split categories (load, clock
advance, reads, other); `outside` is the wall minus the bridge time: the process's own Python, sleeps, child processes
and saves outside a bridge call. A process with one call has no wall and is skipped. MEASURED over the window the log
holds (it is bounded at 20 MB, so it covers hours, not days); the window is printed.
A LOG of the split record (`<data root>/scratch/bridge_split.jsonl`, design/specs/2026-12-14-bridge-split-record/) is read
as it is: one row per process, already split.
"""
import collections
import json
import sys
import datetime

LOAD = ("rimworld/load_game", "rimworld/load_game_ready", "rimworld/start_debug_game", "rimworld/start_debug_game_ready",
        "rimworld/go_to_main_menu", "rimworld/save_game")
TICK = ("rimworld/step_game_ticks", "jawa/safe_advance")


def ts(s):
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def main(argv):
    top = 25
    if "--top" in argv:
        i = argv.index("--top"); top = int(argv[i + 1]); del argv[i:i + 2]
    runs = {}
    starts = {}
    lo = hi = None
    for path in argv:
        for line in open(path, errors="replace"):
            try:
                d = json.loads(line)
            except Exception:  # noqa: BLE001
                continue
            if "outside" in d and "wall" in d:           # a split record row: one process, already split
                r = runs.setdefault("split:%d" % len(runs), {"script": d.get("script"), "t0": 0.0, "t1": float(d["wall"]),
                                                            "cat": collections.Counter(), "tools": collections.Counter()})
                for k, f in (("load", "load"), ("clock", "ticks"), ("reads", "reads"), ("other", "other")):
                    r["cat"][k] += float(d.get(f) or 0)
                lo = hi = 0.0 if lo is None else lo
                continue
            if d.get("ev") == "start":
                starts[d["cid"]] = d
                t = d.get("sent_after") or ts(d["t"])
                r = runs.setdefault(d.get("run"), {"script": d.get("script"), "t0": t, "t1": t,
                                                   "cat": collections.Counter(), "tools": collections.Counter()})
                r["t0"] = min(r["t0"], t)
                lo = t if lo is None else min(lo, t)
            elif d.get("ev") == "end" and d.get("cid") in starts:
                s = starts.pop(d["cid"])
                r = runs[s.get("run")]
                ms = float(d.get("ms") or 0)
                t = (s.get("sent_after") or ts(s["t"])) + ms / 1000.0
                r["t1"] = max(r["t1"], t)
                hi = t if hi is None else max(hi, t)
                tool = s.get("tool")
                k = "load" if tool in LOAD else "clock" if tool in TICK else "reads" if not s.get("mutating") else "other"
                r["cat"][k] += ms / 1000.0
                r["tools"][tool] += ms / 1000.0
    by = collections.defaultdict(lambda: collections.Counter())
    for r in runs.values():
        wall = r["t1"] - r["t0"]
        if wall <= 0:
            continue
        inside = sum(r["cat"].values())
        c = by[r["script"]]
        c["wall"] += wall; c["n"] += 1
        c.update(r["cat"])
        c["outside"] += max(0.0, wall - inside)
    tot = collections.Counter()
    for c in by.values():
        tot.update(c)
    if not tot["wall"]:
        print("0 processes with positive wall time")
        return
    if not hi:
        print("split record rows (each row is one process; no window), %d processes" % sum(c["n"] for c in by.values()))
    else:
      print("window %s to %s UTC, %d processes" % (datetime.datetime.fromtimestamp(lo, datetime.timezone.utc).strftime("%m-%d %H:%M"),
                                                 datetime.datetime.fromtimestamp(hi, datetime.timezone.utc).strftime("%m-%d %H:%M"),
                                                 sum(c["n"] for c in by.values())))
    print("| script | runs | wall s | load | clock advance | reads | other | outside |")
    print("|---|---|---|---|---|---|---|---|")
    for s, c in sorted(by.items(), key=lambda kv: -kv[1]["wall"])[:top]:
        w = c["wall"]
        print("| %s | %d | %.0f | %.0f%% | %.0f%% | %.0f%% | %.0f%% | %.0f%% |" % (
            s, c["n"], w, *(100 * c[k] / w for k in ("load", "clock", "reads", "other", "outside"))))
    w = tot["wall"]
    print("| **all** | %d | %.0f | %.0f%% | %.0f%% | %.0f%% | %.0f%% | %.0f%% |" % (
        tot["n"], w, *(100 * tot[k] / w for k in ("load", "clock", "reads", "other", "outside"))))


if __name__ == "__main__":
    main(sys.argv[1:])
