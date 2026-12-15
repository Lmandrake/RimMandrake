#!/usr/bin/env python3
"""List a Claude Code transcript's tool calls: start (PST), duration s, tool, command head, gap before (thinking)."""
import argparse, json, datetime as dt
from zoneinfo import ZoneInfo
PST = ZoneInfo("America/Los_Angeles")
def ts(s): return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
parser = argparse.ArgumentParser()
parser.add_argument("path")
parser.add_argument("minsec", type=float, nargs="?", default=0)
parser.add_argument("--texts", action="store_true")
args = parser.parse_intermixed_args()
open_ = {}; rows = []; first = last = None; texts = []
for line in open(args.path):
    try: d = json.loads(line)
    except Exception: continue
    t = d.get("timestamp")
    if not t: continue
    t = ts(t); first = first or t; last = t
    m = d.get("message") or {}
    c = m.get("content")
    if not isinstance(c, list): continue
    for b in c:
        if b.get("type") == "tool_use":
            inp = b.get("input", {})
            cmd = inp.get("command") or inp.get("file_path") or inp.get("prompt") or json.dumps(inp)[:200]
            open_[b["id"]] = (t, b["name"], cmd)
        elif b.get("type") == "tool_result" and b.get("tool_use_id") in open_:
            s, name, cmd = open_.pop(b["tool_use_id"])
            rc = b.get("content"); txt = rc if isinstance(rc, str) else " ".join(x.get("text", "") for x in (rc or []) if isinstance(x, dict))
            rows.append((s, (t - s).total_seconds(), name, cmd, txt))
        elif b.get("type") == "text" and m.get("role") == "assistant":
            texts.append((t, b["text"]))
print(f"first {first.astimezone(PST)} last {last.astimezone(PST)} wall {(last-first).total_seconds():.0f}s calls {len(rows)} open {len(open_)}")
for s, du, name, cmd, txt in rows:
    if du >= args.minsec:
        print(f"{s.astimezone(PST):%H:%M:%S} {du:8.1f} {name:6} {cmd.replace(chr(10),' ⏎ ')[:260]}")
for k,(s,name,cmd) in open_.items():
    print(f"OPEN {s.astimezone(PST):%H:%M:%S} {name} {cmd[:260]}")
if args.texts:
    for t, x in texts: print(f"TXT {t.astimezone(PST):%H:%M:%S} {x[:400]!r}")
