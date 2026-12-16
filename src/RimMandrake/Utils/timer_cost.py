#!/usr/bin/env python3
"""Per-invocation timer costs; exit hooks record, Operations reads pending breaches.

    timer_cost.py record SERVICE       called by the shipped ExecStopPost drop-ins
    timer_cost.py pending               pending breaches for the central Operations reader
    timer_cost.py report [--limit N]   newest recorded runs (JSON)
    timer_cost.py acknowledge SERVICE  clear that service's pending cost alarms after inspection

Boundary: design/specs/2026-12-15-timer-cost/boundary.md.
"""
import argparse
import json
import math
import os
from pathlib import Path
import re
import socket
import sqlite3
import subprocess
import time


CEILING_SLACK = 0.01
METRICS = ("wall_s", "cpu_s", "peak_memory_bytes")
PROPERTIES = ("TriggeredBy", "InvocationID", "ControlGroup", "InactiveExitTimestampMonotonic",
              "CPUUsageNSec", "MemoryPeak", "TimeoutStartUSec", "MemoryMax")


def state_dir():
    return Path(os.environ.get("RM_TIMER_COST_DIR") or Path.home() / ".local/state/rimmandrake/timer_cost")


def duration(text):
    """systemctl's time span, in seconds; infinity is an unstated line."""
    if text == "infinity":
        return None
    scales = {"us": 1e-6, "ms": .001, "s": 1, "min": 60, "h": 3600, "d": 86400,
              "w": 604800, "month": 2629800, "y": 31557600}
    part = re.compile(r"([0-9.]+)(" + "|".join(scales) + r")")
    parts = part.findall(text)
    if not parts or part.sub("", text).strip():
        raise ValueError("unreadable TimeoutStartUSec: " + text)
    return sum(float(n) * scales[u] for n, u in parts)


def line_of(props, environ):
    memory = props["MemoryMax"]
    line = {"wall_s": duration(props["TimeoutStartUSec"]), "cpu_s": None,
            "peak_memory_bytes": None if memory == "infinity" else int(memory)}
    overrides = json.loads(environ.get("RM_TIMER_COST_LINE", "{}"))
    if not isinstance(overrides, dict) or set(overrides) - set(METRICS):
        raise ValueError("RM_TIMER_COST_LINE must name wall_s, cpu_s or peak_memory_bytes")
    line.update(overrides)
    for key, value in line.items():
        if value is not None and (isinstance(value, bool) or not isinstance(value, (int, float))
                                  or not math.isfinite(value) or value <= 0):
            raise ValueError("invalid cost line " + key)
    return line


def counter(path, fallback, *, cpu=False):
    try:
        text = path.read_text()
        value = int(dict(s.split() for s in text.splitlines())["usage_usec"]) if cpu else int(text.strip())
        divisor = 1e6 if cpu else 1
    except (OSError, KeyError, ValueError):
        try:
            value = int(fallback)
            divisor = 1e9 if cpu else 1
        except (ValueError, TypeError) as e:
            raise ValueError("unreadable counter " + str(path)) from e
    if value < 0 or value == 2**64 - 1:
        raise ValueError("unset counter " + str(path))
    return value / divisor if cpu else value


def connect(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(directory / "runs.sqlite3")
    db.execute('''CREATE TABLE IF NOT EXISTS runs (
        unit TEXT NOT NULL, invocation TEXT NOT NULL, recorded REAL NOT NULL,
        body TEXT NOT NULL, pending INTEGER NOT NULL, PRIMARY KEY(unit, invocation))''')
    db.execute("CREATE INDEX IF NOT EXISTS runs_pending ON runs(pending, unit)")
    db.execute("CREATE INDEX IF NOT EXISTS runs_time ON runs(recorded DESC)")
    return db


def record(unit, props, cgroup, directory=None, *, now_monotonic=None, environ=None):
    environ = os.environ if environ is None else environ
    if not any(u.endswith(".timer") for u in props.get("TriggeredBy", "").split()):
        return None
    invocation = props.get("InvocationID")
    if not invocation:
        raise ValueError("no InvocationID for " + unit)
    start = int(props["InactiveExitTimestampMonotonic"]) / 1e6
    now_monotonic = time.monotonic() if now_monotonic is None else now_monotonic
    if start <= 0 or now_monotonic < start:
        raise ValueError("no activation timestamp for " + unit)
    cgroup = Path(cgroup)
    row = {"unit": unit, "invocation": invocation, "host": socket.gethostname(),
           "boot": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
           "recorded": time.time(), "wall_s": now_monotonic - start,
           "cpu_s": counter(cgroup / "cpu.stat", props.get("CPUUsageNSec"), cpu=True),
           "peak_memory_bytes": counter(cgroup / "memory.peak", props.get("MemoryPeak")),
           "result": environ.get("SERVICE_RESULT", "unknown"),
           "exit_code": environ.get("EXIT_CODE"), "exit_status": environ.get("EXIT_STATUS"),
           "line": line_of(props, environ)}
    # MemoryMax is the kernel's own ceiling: a cgroup that reclaims page cache at it peaks a few KB past it and
    # succeeds (rm-ops-census 2026-12-16: 2147672064 on 2G, result success). That is no breach; an OOM kill
    # (result not success) or a clear overshoot is. A line the service states itself stays exact.
    slack = {"peak_memory_bytes": 0 if "peak_memory_bytes" in json.loads(environ.get("RM_TIMER_COST_LINE", "{}"))
             or row["result"] != "success" else CEILING_SLACK}
    row["over"] = {k: {"observed": row[k], "line": row["line"][k]} for k in METRICS
                   if row["line"][k] is not None and row[k] > row["line"][k] * (1 + slack.get(k, 0))}
    db = connect(directory or state_dir())
    try:
        with db:
            db.execute("INSERT OR IGNORE INTO runs VALUES (?, ?, ?, ?, ?)",
                       (unit, invocation, row["recorded"], json.dumps(row), int(bool(row["over"]))))
    finally:
        db.close()
    return row


def history(directory=None, *, limit=20):
    db = connect(directory or state_dir())
    try:
        return [json.loads(r[0]) for r in db.execute("SELECT body FROM runs ORDER BY recorded DESC LIMIT ?", (limit,))]
    finally:
        db.close()


def pending(directory=None):
    directory = Path(directory or state_dir())
    if not (directory / "runs.sqlite3").is_file():
        raise FileNotFoundError("no timer cost records in " + str(directory))
    db = connect(directory)
    try:
        # One newest pending breach per service. Old invocations stay indexed in the history.
        return [json.loads(r[0]) for r in db.execute('''SELECT body FROM runs WHERE rowid IN
            (SELECT MAX(rowid) FROM runs WHERE pending=1 GROUP BY unit) ORDER BY unit''')]
    finally:
        db.close()


def acknowledge(unit, directory=None):
    db = connect(directory or state_dir())
    try:
        with db:
            return db.execute("UPDATE runs SET pending=0 WHERE unit=? AND pending=1", (unit,)).rowcount
    finally:
        db.close()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("pending")
    sub.add_parser("record").add_argument("unit")
    sub.add_parser("acknowledge").add_argument("unit")
    sub.add_parser("report").add_argument("--limit", type=int, default=20)
    args = parser.parse_args(argv)
    try:
        if args.command == "record":
            r = subprocess.run(["systemctl", "--user", "show", args.unit,
                                "-p", ",".join(PROPERTIES)], capture_output=True, text=True, check=True, timeout=30)
            props = dict(s.split("=", 1) for s in r.stdout.splitlines() if "=" in s)
            cg = Path("/sys/fs/cgroup") / (props.get("ControlGroup") or "missing").lstrip("/")
            row = record(args.unit, props, cg)
            if row is not None:
                print("TIMER COST: " + json.dumps(row, sort_keys=True))
        elif args.command == "pending":
            print(json.dumps(pending()))
        elif args.command == "report":
            print(json.dumps(history(limit=args.limit), indent=2))
        else:
            print("ACKNOWLEDGED %s: %d breach(es)" % (args.unit, acknowledge(args.unit)))
        return 0
    except (OSError, ValueError, KeyError, sqlite3.Error, subprocess.SubprocessError) as e:
        print("TIMER COST NOT READ: " + str(e))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
