#!/usr/bin/env python3
"""Per scene_runs folder in [since, until) (folder-name time, local): the item it drove for (lock line in receipts), game,
s.run count, ticks played and clock seconds inside s.run, per speed. Reads each trace's first line and last ~8 KB only."""
import json, sys, os, glob, re, collections
root, since, until = sys.argv[1], sys.argv[2], sys.argv[3]
def last_obj(f):
    with open(f, "rb") as h:
        h.seek(0, 2); n = h.tell(); h.seek(max(0, n - 8192)); tail = h.read().decode("utf-8", "replace").splitlines()
    tick = mono = None
    for line in reversed(tail):
        try: r = json.loads(line)
        except Exception: continue
        if tick is None and r.get("tick") is not None: tick = r["tick"]
        if mono is None and "mono" in r: mono = r["mono"]
        if tick is not None and mono is not None: break
    return tick, mono
for d in sorted(glob.glob(os.path.join(root, "2026*"))):
    b = os.path.basename(d)
    if not (since <= b[:15] < until): continue
    item = None
    rp = os.path.join(d, "receipts.jsonl")
    if os.path.exists(rp):
        with open(rp, errors="replace") as f: head = f.read(100000)
        m = re.search(r"for: (RIM[A-Z_0-9]+)", head); item = m.group(1) if m else None
    per = collections.defaultdict(lambda: [0, 0, 0.0])
    for f in glob.glob(os.path.join(d, "trace_*.jsonl")):
        try:
            with open(f, errors="replace") as h: o = json.loads(h.readline())
        except Exception: continue
        if o.get("rec") != "open" or o.get("tick") is None: continue
        t1, m1 = last_obj(f)
        if t1 is None or m1 is None: continue
        p = per[o.get("speed")]; p[0] += 1; p[1] += t1 - o["tick"]; p[2] += m1 - o["mono"]
    print(json.dumps({"dir": b, "item": item, "speeds": {k: {"runs": v[0], "ticks": v[1], "clock_s": round(v[2], 1)} for k, v in per.items()}}), flush=True)
