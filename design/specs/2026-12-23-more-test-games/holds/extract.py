#!/usr/bin/env python3
"""extract.py OUT.jsonl [--hours N]: one row per tool use of each Claude transcript of this machine in the last N hours (default 25).

Row: {"s": slug/session[/agent], "t0": epoch of the tool use, "t1": epoch of its result or null, "n": tool, "c": command or
file (cut to 1500), "bg": true when it ran in the background}, and {"s", "say": [epochs of every record]} once per
transcript. Read only. Three processes at low priority: the games share this machine.
"""
import argparse
import calendar
import glob
import json
import multiprocessing
import os
import time


def ep(s):
    return calendar.timegm(time.strptime(s[:19], "%Y-%m-%dT%H:%M:%S")) + float("0" + s[19:].rstrip("Z") if s[19:20] == "." else 0)


def one(job):
    path, since = job
    rows, open_, say = [], {}, []
    s = path.split("/projects/", 1)[1][:-6]
    with open(path, encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            if '"timestamp"' not in ln:
                continue
            try:
                r = json.loads(ln)
                t = ep(r["timestamp"])
            except (ValueError, KeyError, TypeError):
                continue
            if t < since:
                continue
            say.append(int(t))
            c = (r.get("message") or {}).get("content")
            for b in c if isinstance(c, list) else []:
                if not isinstance(b, dict):
                    continue
                if b.get("type") == "tool_use":
                    i = b.get("input") or {}
                    row = {"s": s, "t0": t, "t1": None, "n": b.get("name"), "bg": bool(i.get("run_in_background")),
                           "c": str(i.get("command") or i.get("file_path") or i.get("description") or "")[:1500]}
                    open_[b.get("id")] = row
                    rows.append(row)
                elif b.get("type") == "tool_result" and b.get("tool_use_id") in open_:
                    open_[b["tool_use_id"]]["t1"] = t
    if say:
        rows.append({"s": s, "say": sorted(set(say))})
    return rows


def main():
    ap = argparse.ArgumentParser(description="one row per tool use of this machine's Claude transcripts")
    ap.add_argument("out")
    ap.add_argument("--hours", type=float, default=25.0)
    a = ap.parse_args()
    os.nice(10)
    seen, new = set(), time.time() - a.hours * 3600
    for root in (os.path.expanduser("~/.claude/projects"), os.path.expanduser("~/.claude-accounts/*/projects")):
        for p in glob.glob(root + "/**/*.jsonl", recursive=True):
            q = os.path.realpath(p)
            if os.path.getmtime(q) > new and "MORE-TEST-GAMES" not in q:
                seen.add(q)
    with multiprocessing.Pool(3) as pool, open(a.out, "w") as out:
        for rows in pool.imap_unordered(one, [(p, new) for p in sorted(seen)], chunksize=4):
            for r in rows:
                out.write(json.dumps(r) + "\n")
    print("%d transcripts" % len(seen))


if __name__ == "__main__":
    main()
