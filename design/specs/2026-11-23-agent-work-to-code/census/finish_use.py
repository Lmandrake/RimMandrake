#!/usr/bin/env python3
"""finish_use.py: tool calls and sessions per window that run finish.py, ./publish or cli.py close, from the transcripts
of the machine it runs on (run it on Archmagi and SteveDesktop and sum). The windows are the constant W (UTC): edit
them. A file older than the first window is skipped by its time. Item RIMMANDRAKE_READ_LANDING_COMMAND_WEEK_THEN_PICK_OF_THREE
(`../rank1_measured.md`)."""
import os, json, datetime as dt, collections, sys
P = os.path.expanduser("~/.claude/projects")
W = {"A": ("2026-12-04T16:00:00", "2026-12-11T16:00:00"), "B": ("2026-12-11T08:00:00", "2026-12-18T08:00:00")}
c = {w: collections.Counter() for w in W}
for root, _, files in os.walk(P):
    for f in files:
        if not f.endswith(".jsonl"): continue
        fp = os.path.join(root, f)
        try: m = dt.datetime.fromtimestamp(os.path.getmtime(fp), dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
        except OSError: continue
        if m < min(a for a, _ in W.values()): continue
        hits = {w: set() for w in W}
        with open(fp, errors="replace") as fh:
            for line in fh:
                if '"tool_use"' not in line: continue
                try: d = json.loads(line)
                except ValueError: continue
                ts = (d.get("timestamp") or "")[:19]
                for blk in ((d.get("message") or {}).get("content") or []):
                    if not isinstance(blk, dict) or blk.get("type") != "tool_use": continue
                    cmd = str((blk.get("input") or {}).get("command") or "")
                    for w, (a, b) in W.items():
                        if a <= ts < b:
                            if "finish.py" in cmd: hits[w].add("finish"); c[w]["finish_calls"] += 1
                            if "./publish" in cmd: hits[w].add("publish"); c[w]["publish_calls"] += 1
                            if "cli.py close" in cmd or "rimflow close" in cmd: hits[w].add("close"); c[w]["close_calls"] += 1
        for w in W:
            for h in hits[w]: c[w]["sessions_" + h] += 1
for w in W: print(os.uname().nodename, w, dict(c[w]))
