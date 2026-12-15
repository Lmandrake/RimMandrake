#!/usr/bin/env python3
"""Timeline of one transcript: phases (consecutive calls of one bucket merged), each with wall s, and the six-way split.
Buckets from time_split.py (the 2026-12-14 page's classifier). Prints JSON on the last line."""
import json, sys, os, re, collections, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "live_test_time_2026-12-14"))  # time_split.py
import time_split as T
from zoneinfo import ZoneInfo
P = ZoneInfo("America/Los_Angeles")
SIX = {
 "clock or driver between calls (scene library: the clock runs here)": ["calls outside the bridge"],
 "game clock (safe_advance/step, split lines)": ["clock advance"],
 "game paused under our own calls": ["bridge reads", "staging (bridge writes)"],
 "loads, restarts, deploys, builds": ["game start, load and stop", "game load inside a scene", "mod-list swap", "deploy", "build (C#)", "offline gate before the game"],
 "wait for a game or a lock": ["wait for a game"],
 "model thinking": ["agent thinking"],
 "UNREAD (live call, no split printed)": ["live, no split printed"],
 "other work (publish, selftests, records, reads, judges, fresh reads, other commands)": ["landing (publish, sync)", "selftests and offline checks", "records (rimflow, ledger, results)", "reading and editing files", "other commands", "subagents", "judge looks", "fresh reads"],
}
def main(path, unit):
    ev = []
    for line in open(path, errors="replace"):
        try: d = json.loads(line)
        except Exception: continue
        t = T.ts(d.get("timestamp") or "")
        if t is None: continue
        m = d.get("message"); c = m.get("content") if isinstance(m, dict) else None
        ev.append((t, d.get("type"), c if isinstance(c, list) else []))
    ev.sort(key=lambda e: e[0])
    pend = {}; calls = []
    for t, typ, content in ev:
        for b in content:
            if not isinstance(b, dict): continue
            if typ == "assistant" and b.get("type") == "tool_use":
                inp = b.get("input") or {}
                cmd = inp.get("command", "") if b.get("name") == "Bash" else b.get("name")
                k = T.kind_of_bash(cmd, {}) if b.get("name") == "Bash" else ("reading and editing files" if b.get("name") in ("Read","Edit","Write","Grep","Glob") else "other commands")
                pend[b.get("id")] = (t, k, cmd or "")
            elif b.get("type") == "tool_result" and b.get("tool_use_id") in pend:
                t0, k, cmd = pend.pop(b["tool_use_id"])
                txt = T.result_text(b)
                if t - t0 >= 30 and k not in ("live", "judge looks") and (T.HELD.search(cmd) or T.HELD.search(txt[-3000:])): k = "wait for a game"
                if k == "wait": k = "wait for a game" if T.HELD.search(cmd + txt[-2000:]) else "other commands"
                calls.append((t0, t, k, cmd))
    calls.sort()
    # phases: merge consecutive calls of the same bucket when the gap between them < 300 s
    phases = []
    for t0, t1, k, cmd in calls:
        if phases and phases[-1]["k"] == k and t0 - phases[-1]["t1"] < 300:
            p = phases[-1]; p["t1"] = max(p["t1"], t1); p["n"] += 1
        else:
            phases.append(dict(k=k, t0=t0, t1=t1, n=1, cmd=cmd[:140].replace("\n", " ")))
    c, wall = T.analyze(path)
    six = {name: round(sum(c.get(b, 0) for b in bs)) for name, bs in SIX.items()}
    between = round(c.get(T.BETWEEN, 0))
    print(f"== {unit}  {dt.datetime.fromtimestamp(ev[0][0], P):%m-%d %H:%M} -> {dt.datetime.fromtimestamp(ev[-1][0], P):%m-%d %H:%M}  wall {wall:.0f}s  (resumed-later gaps {between}s not in the run)")
    for p in phases:
        phase_wall = p["t1"] - p["t0"]
        if phase_wall >= 300:
            print(f"   {dt.datetime.fromtimestamp(p['t0'], P):%m-%d %H:%M}  {phase_wall:7.0f}s in {p['n']:3d} calls  {p['k']:<38} {p['cmd'][:110]}")
    print("   SIX:", json.dumps(six))
    print(json.dumps({"unit": unit, "wall": wall, "between": between, "six": six, "buckets": {k: round(v) for k, v in c.items()}}))
if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
