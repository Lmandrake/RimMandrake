#!/usr/bin/env python3
"""Replay job_watch.py's own rules over the records of the past days, as if it had looked every 5 minutes.

    job_watch_replay.py runs [--days 7]     each case in this machine's transcripts, one JSON line each (run it on both machines)
    job_watch_replay.py art                 the art queue and the Codex week of 2026-12-22 to 25
Page: design/specs/2026-12-25-job-watcher/boundary.md §REPLAY. It changes nothing.
Not replayed: whether a detached run held a game (no history of it is kept), so its WAIT cases are not counted.
"""
import bisect
import glob
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import job_watch as W  # noqa: E402

TICK = 300


def holds_history():
    rows = [r for r in W.read_rows(os.path.join(W.HANSOLO, "state", "locks.jsonl")) if r.get("games")]
    rows.sort(key=lambda r: r["t"])
    times = [r["t"] for r in rows]

    def held(label, t):
        i = bisect.bisect_right(times, t) - 1
        return i >= 0 and any(g.get("state") == "HELD" and re.match(re.escape(label) + r"(?!\w)", str(g.get("purpose")))
                              for g in rows[i]["games"].values())
    return held


def long_calls(path):
    """-> [(start, end)] of the silences of 5 minutes and more: a case can only begin in one."""
    out, last = [], None
    with open(path, encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            if '"assistant"' not in ln and '"user"' not in ln:      # a tool_progress row is no sign of work
                continue
            try:
                d = json.loads(ln)
                t = W.epoch(d.get("timestamp") or d["written_at"]) if d.get("type") in ("assistant", "user") else None
            except (ValueError, KeyError, AttributeError):
                continue
            if t is None:
                continue
            if last and t - last >= TICK:
                out.append((last, t))
            last = t
    return out


def replay(path, run, kind, held):
    seen, ended = set(), {}
    for a, b in long_calls(path):
        t = a - a % TICK + TICK
        while t < b:
            for c in W.wait_cases({"run": run, "kind": kind, "path": path, "holds": held(t)}, t, ended):
                if c["key"] not in seen:
                    seen.add(c["key"])
                    if c["kind"] == "SLEEP":
                        ended[c["key"]] = c["same"]
                    print(json.dumps(dict(c, named=t, left=round(b - t), clock=W.pacific(t))), flush=True)
            t += TICK


def runs(days):
    LW, since = W.long_wait(), time.time() - days * 86400
    LW.TAIL_BYTES = 1 << 40
    history, n = holds_history(), 0
    for p in sorted(glob.glob(os.path.join(W.HANSOLO, "runs", "*", "metrics", "*.jsonl"))):
        label = os.path.join(os.path.dirname(os.path.dirname(p)), "LABEL")
        if re.search(r"_s\d+\.jsonl$", p) and os.path.getmtime(p) > since and os.path.exists(label):
            with open(label, encoding="utf-8") as fh:
                lab = fh.read().strip()
            replay(p, os.path.basename(os.path.dirname(os.path.dirname(p))), "HanSolo", lambda t, lab=lab: history(lab, t))
            n += 1
    for p in sorted(glob.glob(os.path.expanduser("~/.claude/projects/*-det*/*.jsonl"))):
        if os.path.getmtime(p) > since:
            replay(p, os.path.basename(os.path.dirname(p))[-60:], "detached", lambda t: False)
            n += 1
    print(json.dumps({"kind": "SESSIONS READ", "n": n}))


def art():
    import demand_line
    box = os.path.join(W.DATA, "artpipe")
    left, order, meter = {}, [], []
    for r in lines(os.path.join(box, "registry.jsonl")):
        if r.get("event") == "queued":
            order.append((r["ts"], +1, r.get("job_id") or r.get("target")))
    for r in lines(os.path.join(box, "throughput.jsonl")):
        order.append((r["ts"], -1, r["id"]))             # a job that failed has a row here too
        m = r.get("meter_after") or {}
        if m.get("ok") and m.get("primary_window_minutes") == 10080:
            meter.append((r["ts"], m["primary_used_percent"], m["primary_resets_at"]))
    order.sort(key=lambda r: r[0])
    paused, t, i, seen, told = W.epoch("2026-12-22T10:10:50-08:00"), W.epoch("2026-12-23T12:00:00-08:00"), 0, {}, set()
    while t < W.epoch("2026-12-25T15:05:00-08:00"):
        while i < len(order) and order[i][0] <= t:
            if order[i][1] > 0:
                left[order[i][2]] = order[i][0]
            else:
                left.pop(order[i][2], None)
            i += 1
        waiting = sum(at > paused for at in left.values())      # 25 older jobs were never drawn: they had left the folder
        f = {"pending": waiting, "active": 0, "feeder": "inactive", "daemon": "active", "covered": None,
             "back": "timer-resume-20261222-101050.timer starts it again; no reason was recorded"}
        got = W.art_cases(f, seen, t)
        now = [m for m in meter if m[0] <= t][-1:]
        for _, used, reset in now:
            h = (reset - t) / 3600
            e = demand_line.expiring_allowance(left=100 - used, hours_to_reset=h, rate_pct_h=0.0)
            got += W.account_cases({"codex": {"hours_to_reset": h, "reset": reset, "expiring_status": e["status"],
                                              "expiring_unused_pts": e["expiring_unused_pts"]}}, {"window_h": 24, "min_at_risk_pts": 5}, t)
        for c in got:
            if c["key"] not in told:
                told.add(c["key"])
                print("%s | %s | %s" % (W.pacific(t), c["kind"], c["text"]))
        t += TICK
    print("Codex meter before the reset:", [(W.pacific(a), u, W.pacific(r)) for a, u, r in meter if a < t][-1:])


def lines(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            try:
                yield json.loads(ln)
            except ValueError:
                continue


if __name__ == "__main__":
    if sys.argv[1:2] == ["art"]:
        art()
    else:
        runs(float(sys.argv[3]) if sys.argv[2:3] == ["--days"] else 7)
