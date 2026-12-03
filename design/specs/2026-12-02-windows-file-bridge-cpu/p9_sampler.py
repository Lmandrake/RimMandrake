#!/usr/bin/env python3
"""Sample which Linux processes wait on the 9P file bridge (/mnt/c, /mnt/d), with no root.

Instrument of item RIMMANDRAKE_MEASURE_WINDOWS_FILE_BRIDGE_ONE_CORE_FIFTEEN_CPU_DAYS. Measures; changes nothing.

How: every --interval seconds, read /proc/<pid>/task/<tid>/wchan of each readable task. A task whose wchan starts
with "p9_" is blocked in a 9P call (p9_client_rpc / p9_client_zc_rpc), so the Windows file server (dllhost.exe,
Plan9FileSystem) is working for it at that moment. Samples per process are proportional to the time that process keeps
the server busy. Tasks of other users are unreadable without root: they are counted as UNREADABLE, never as zero.

Output: one JSON object on stdout (or --out): per-process sample counts, the paths each sampled process holds open
under /mnt, its cwd, the number of sweeps, and the unreadable-task count.
"""
import argparse
import json
import os
import time
from collections import Counter, defaultdict


def tasks():
    """(pid, tid, readable): a task of another user reads "0" from wchan without root, so it is not readable."""
    me = os.geteuid()
    for pid in os.listdir("/proc"):
        if not pid.isdigit():
            continue
        try:
            ok = me == 0 or os.stat(f"/proc/{pid}").st_uid == me
            for tid in os.listdir(f"/proc/{pid}/task"):
                yield pid, tid, ok
        except OSError:
            continue


def read(path):
    try:
        with open(path, "rb") as f:
            return f.read().decode("utf-8", "replace")
    except OSError:
        return None


def describe(pid):
    cmd = read(f"/proc/{pid}/cmdline")
    cmd = cmd.replace("\0", " ").strip()[:300] if cmd else "(gone)"
    try:
        cwd = os.readlink(f"/proc/{pid}/cwd")
    except OSError:
        cwd = "(unreadable)"
    mnt = Counter()
    try:
        for fd in os.listdir(f"/proc/{pid}/fd"):
            try:
                t = os.readlink(f"/proc/{pid}/fd/{fd}")
            except OSError:
                continue
            if t.startswith("/mnt/"):
                mnt[t] += 1
    except OSError:
        pass
    return {"cmd": cmd, "cwd": cwd, "mnt_fds": dict(mnt.most_common(10))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=60.0)
    ap.add_argument("--interval", type=float, default=0.02)
    ap.add_argument("--out")
    a = ap.parse_args()
    me = str(os.getpid())
    hits = Counter()
    wchans = defaultdict(Counter)
    info = {}
    sweeps = unreadable = readable = 0
    task_list = list(tasks())
    t_end = time.monotonic() + a.seconds
    last_rescan = time.monotonic()
    while time.monotonic() < t_end:
        t0 = time.monotonic()
        if t0 - last_rescan > 1.0:
            task_list = list(tasks())
            last_rescan = t0
        sweeps += 1
        for pid, tid, ok in task_list:
            if pid == me:
                continue
            if not ok:
                unreadable += 1
                continue
            w = read(f"/proc/{pid}/task/{tid}/wchan")
            if w is None:
                continue
            readable += 1
            if w.startswith("p9_"):
                hits[pid] += 1
                wchans[pid][w] += 1
                if pid not in info:
                    info[pid] = describe(pid)
        dt = time.monotonic() - t0
        if dt < a.interval:
            time.sleep(a.interval - dt)
    for pid in hits:  # refresh fds at the end, once, for processes still alive
        d = describe(pid)
        if d["cmd"] != "(gone)":
            info[pid]["mnt_fds_end"] = d["mnt_fds"]
    res = {
        "seconds": a.seconds, "interval": a.interval, "sweeps": sweeps,
        "readable_task_reads": readable, "unreadable_task_reads": unreadable,
        "total_p9_samples": sum(hits.values()),
        "procs": [dict(pid=p, samples=n, wchan=dict(wchans[p]), **info[p]) for p, n in hits.most_common()],
    }
    s = json.dumps(res, indent=1)
    if a.out:
        with open(a.out, "w") as f:
            f.write(s)
    else:
        print(s)


if __name__ == "__main__":
    main()
