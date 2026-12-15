#!/usr/bin/env python3
"""Per scene_runs folder: count s.run traces, ticks played per speed, wall (mono first->last) per speed, ticks/s."""
import json, sys, glob, os, collections
for d in sys.argv[1:]:
    per = collections.defaultdict(lambda: [0, 0, 0.0, 0])   # speed -> runs, ticks, wall, maxticks-sum
    sizes = collections.Counter()
    for f in glob.glob(os.path.join(d, "trace_*.jsonl")):
        first = last = None; speed = None; t0 = t1 = None; m0 = m1 = None
        for line in open(f, errors="replace"):
            try: r = json.loads(line)
            except Exception: continue
            if r.get("rec") == "open": speed = r.get("speed"); t0 = r.get("tick"); m0 = r.get("mono"); mx = r.get("maxTicks")
            if "tick" in r and r.get("tick") is not None: t1 = r["tick"]
            if "mono" in r: m1 = r["mono"]
        if speed is None or t0 is None: continue
        p = per[speed]; p[0] += 1; p[1] += (t1 - t0); p[2] += (m1 - m0); p[3] += mx or 0
        sizes[(t1 - t0) // 100 * 100] += 1
    for sp, (n, ticks, wall, mx) in per.items():
        print(f"{os.path.basename(d)} {sp}: runs {n} ticks {ticks} clock-wall {wall:.0f}s tps {ticks/wall if wall else 0:.0f}")
    print("   ticks per run (bucket of 100: count):", dict(sorted(sizes.items())[:12]), "...", "max", max(sizes) if sizes else None)
