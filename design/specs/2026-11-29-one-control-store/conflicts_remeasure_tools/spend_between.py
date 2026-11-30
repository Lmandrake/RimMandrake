#!/usr/bin/env python3
"""stdin: JSON lines {file, ts, landed_ts, sha}. For each, weighted_v2 tokens of the assistant turns of that transcript
with timestamp in [ts, landed_ts] (deduped by message id). Prints JSON lines with spend, or spend null when unpriced."""
import json, sys
from datetime import datetime
P = {"claude-fable-5-2": (8, 10, 16, 0.20, 40), "claude-opus-5-5": (4, 5, 8, 0.20, 20), "claude-sonnet-5-5": (2, 2.5, 4, 0.10, 10),
     "claude-opus-5": (5, 6.25, 10, 0.5, 25), "claude-sonnet-5": (2, 2.5, 4, 0.2, 10)}
rows = [json.loads(l) for l in sys.stdin if l.strip()]
by = {}
for r in rows:
    by.setdefault(r["file"], []).append(r)
for f, rs in by.items():
    turns = {}
    with open(f, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if '"usage"' not in line:
                continue
            try:
                ev = json.loads(line)
                ts = datetime.fromisoformat(ev["timestamp"].replace("Z", "+00:00")).timestamp()
            except (ValueError, KeyError):
                continue
            m = ev.get("message") or {}
            u = m.get("usage")
            if ev.get("type") != "assistant" or not u:
                continue
            turns[m.get("id") or (ts, line[:50])] = (ts, m.get("model"), u)
    for r in rs:
        tot, unpriced, n = 0.0, set(), 0
        if r.get("landed_ts") is None:
            print(json.dumps(dict(r, spend=None, turns=0))); continue
        for ts, model, u in turns.values():
            if not (r["ts"] <= ts <= r["landed_ts"]):
                continue
            n += 1
            p = P.get(model)
            if not p:
                unpriced.add(model); continue
            cc = u.get("cache_creation") or {}
            w5 = cc.get("ephemeral_5m_input_tokens", u.get("cache_creation_input_tokens", 0) if not cc else 0)
            w1 = cc.get("ephemeral_1h_input_tokens", 0)
            tot += (u.get("input_tokens", 0) * p[0] + w5 * p[1] + w1 * p[2] + u.get("cache_read_input_tokens", 0) * p[3]
                    + u.get("output_tokens", 0) * p[4]) / 4
        print(json.dumps(dict(r, spend=tot, turns=n, unpriced=sorted(x for x in unpriced if x))))
