#!/usr/bin/env python3
"""Find publish conflict and push-race refusals in Claude transcripts (census.md method, conflicts only).

Usage: refusal_search.py <since-epoch> <until-epoch> <projects-dir>
Prints one JSON line per distinct refusal text: {"ts", "kind", "paths", "text", "file"} and a final
{"summary": {...}} line with files scanned and unreadable, so zero rows and a failed look stay apart.
"""
import glob, json, os, re, sys
from datetime import datetime

since, until, root = float(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
CONFLICT = re.compile(r"REFUSED: replaying ([0-9a-f]+) onto origin/main stopped on a conflict in: (.*?)\. Your commit")
RACE = re.compile(r"REFUSED: origin kept moving[^\n]*")
seen = {}
scanned = unreadable = 0


def texts(content):
    if isinstance(content, str):
        yield content
    elif isinstance(content, list):
        for c in content:
            if isinstance(c, dict):
                if c.get("type") == "text":
                    yield c.get("text") or ""
                elif "content" in c:
                    yield from texts(c["content"])


for f in glob.glob(os.path.join(root, "**", "*.jsonl"), recursive=True):
    try:
        if os.path.getmtime(f) < since:
            continue
    except OSError:
        unreadable += 1
        continue
    scanned += 1
    try:
        fh = open(f, encoding="utf-8", errors="replace")
    except OSError:
        unreadable += 1
        continue
    with fh:
        for line in fh:
            if "REFUSED" not in line:
                continue
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            msg = ev.get("message") or {}
            if ev.get("type") != "user" or not isinstance(msg.get("content"), list):
                continue
            try:
                ts = datetime.fromisoformat(ev["timestamp"].replace("Z", "+00:00")).timestamp()
            except (KeyError, ValueError):
                continue
            if not (since <= ts < until):
                continue
            for part in msg["content"]:
                if not isinstance(part, dict) or part.get("type") != "tool_result":
                    continue
                for t in texts(part.get("content")):
                    for m in CONFLICT.finditer(t):
                        key = m.group(0)
                        if key not in seen:
                            seen[key] = {"ts": ts, "kind": "conflict", "sha": m.group(1),
                                         "paths": [p.strip() for p in m.group(2).split(",")], "file": f}
                    for m in RACE.finditer(t):
                        key = m.group(0) + "|" + str(int(ts // 60))
                        if key not in seen:
                            seen[key] = {"ts": ts, "kind": "push_race", "paths": [], "file": f}
for v in sorted(seen.values(), key=lambda v: v["ts"]):
    print(json.dumps(v))
print(json.dumps({"summary": {"scanned": scanned, "unreadable": unreadable, "rows": len(seen)}}))
