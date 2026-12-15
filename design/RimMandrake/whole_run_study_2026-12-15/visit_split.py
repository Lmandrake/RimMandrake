#!/usr/bin/env python3
"""Per bridge client process (run id): wall, game-clock spans (chains of jawa/run_until polls), bridge time by tool, gaps."""
import json, sys, collections, datetime as dt
from zoneinfo import ZoneInfo
P = ZoneInfo("America/Los_Angeles")
def ts(s): return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
starts, calls = {}, collections.defaultdict(list)
for path in sys.argv[1:]:
    for line in open(path, errors="replace"):
        try: d = json.loads(line)
        except Exception: continue
        if d.get("ev") == "start": starts[d["cid"]] = d
        elif d.get("ev") == "end" and d["cid"] in starts:
            s = starts.pop(d["cid"]); t0 = s.get("sent_after") or ts(s["t"])
            calls[s.get("run")].append((t0, t0 + (d.get("ms") or 0) / 1000, s["tool"], s.get("script"), d.get("outcome")))
for run, cs in calls.items():
    cs.sort()
    end = max(call[1] for call in cs)
    wall = end - cs[0][0]
    if wall < 60: continue
    tools = collections.Counter(); busy = 0
    for a, b, tool, *_ in cs: tools[tool] += b - a; busy += b - a
    # clock spans: maximal chains of run_until calls where every gap between consecutive run_until calls < 3 s
    ru = [c for c in cs if c[2] == "jawa/run_until"]
    spans = []; cur = None
    for a, b, *_ in ru:
        if cur and a - cur[1] < 3: cur[1] = b
        else:
            if cur: spans.append(cur)
            cur = [a, b]
    if cur: spans.append(cur)
    clock = sum(b - a for a, b in spans)
    # gaps > 1 s between any two consecutive calls, outside clock spans
    gaps = 0; ngaps = 0
    for (a1, b1, *_), (a2, *_r) in zip(cs, cs[1:]):
        g = a2 - b1
        if g > 1 and not any(sa <= b1 and a2 <= sb for sa, sb in spans): gaps += g; ngaps += 1
    print(f"{dt.datetime.fromtimestamp(cs[0][0], P):%H:%M:%S}-{dt.datetime.fromtimestamp(end, P):%H:%M:%S} {cs[0][3]} run={run} calls={len(cs)} wall={wall:.0f}s clock_spans={len(spans)} clock={clock:.0f}s bridge_busy={busy:.0f}s gaps>1s={ngaps} sum={gaps:.0f}s")
    print("   spans:", " ".join(f"{b-a:.0f}" for a, b in spans if b - a > 5))
    print("   top tools:", ", ".join(f"{k} {v:.0f}s" for k, v in tools.most_common(8)))
