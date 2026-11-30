#!/usr/bin/env python3
"""For each conflict row (stdin: JSON lines with file, ts, sha), find in the same transcript the first
'PUBLISHED <sha>' tool result after the refusal, and the next REFUSED. Prints JSON lines:
{"sha", "file", "ts", "landed_ts" or null, "looked": true|false}."""
import json, re, sys
from datetime import datetime

PUB = re.compile(r"PUBLISHED [0-9a-f]{7,40}")
rows = [json.loads(l) for l in sys.stdin if l.strip()]
byfile = {}
for r in rows:
    byfile.setdefault(r["file"], []).append(r)
for f, rs in byfile.items():
    pubs = []
    looked = True
    try:
        with open(f, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                if "PUBLISHED" not in line:
                    continue
                try:
                    ev = json.loads(line)
                    ts = datetime.fromisoformat(ev["timestamp"].replace("Z", "+00:00")).timestamp()
                except (ValueError, KeyError):
                    continue
                if ev.get("type") != "user":
                    continue
                if PUB.search(json.dumps(ev.get("message", {}))):
                    pubs.append(ts)
    except OSError:
        looked = False
    for r in rs:
        nxt = [t for t in pubs if t > r["ts"]]
        print(json.dumps({"sha": r.get("sha"), "file": f, "ts": r["ts"], "looked": looked,
                          "landed_ts": min(nxt) if nxt else None}))
