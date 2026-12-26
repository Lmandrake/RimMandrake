#!/usr/bin/env python3
"""fleet_start_check: did the fleet windows begin to open within 2 minutes of the last logon on Archmagi? Page:
design/specs/2026-12-25-fleet-start/boundary.md. rm-deadman runs it as the arm `fleet_start`.

    python3 src/RimMandrake/Utils/fleet_start_check.py     one line; exit 0 in time, 1 late or missing, 3 not seen

launch_fleet.ps1 writes one line for each real launch to ops_watch/fleet_launch.jsonl: `began` (epoch) and `by`, the program
that started it (`svchost` is the Windows Task Scheduler, `explorer` a click). Windows is asked for the logon time once for
each boot of WSL, which \\WSL Keepalive starts at a logon. The answer stands in ops_watch/fleet_start.json, one verdict for
each logon.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "rimflow")]

RECORD_NAME = "fleet_launch.jsonl"
IN_TIME_S = 120          # the promise: the task waits 30 s of it
# budget: danger=a logon judged before the launch could begin; ends no work: a younger logon waits for the next pass
SETTLE_S = 300
CLOCK_S = 30             # the two clocks (Windows, WSL) may differ by this much
BY_TASK = "svchost"
# Event 21 of this log is "Session logon succeeded"; any user may read it (measured 2026-12-25).
ASK = ("$ErrorActionPreference = 'Stop'; $e = Get-WinEvent -MaxEvents 1 -FilterHashtable @{LogName="
       "'Microsoft-Windows-TerminalServices-LocalSessionManager/Operational'; Id=21}; "
       "([DateTimeOffset]$e.TimeCreated).ToUnixTimeSeconds()")


def ask_logon():
    """-> the epoch of the last logon. OSError or ValueError when Windows did not say."""
    import install_fleet_shortcut as I
    rc, out, err = I.powershell(ASK)
    if rc:
        raise OSError("powershell exit %s: %s" % (rc, err))
    return int(out)


def clock(t):
    return time.strftime("%Y-%m-%d %-I:%M:%S %p %Z", time.localtime(t))


def judge(logon, text, now):
    """-> (status, words): "ok", "alarm" or "unread". Pure. `text`: the launch record, None when there is no file."""
    if now - logon < SETTLE_S:
        return "unread", "the logon is under %d s old" % SETTLE_S
    rows, bad = [], 0
    for line in (text or "").splitlines():
        try:
            d = json.loads(line)
            rows.append((float(d["began"]), str(d["by"])))
        except (ValueError, TypeError, KeyError):
            bad += 1
    after = sorted(r for r in rows if r[0] >= logon - CLOCK_S)
    if any(by == BY_TASK and t <= logon + IN_TIME_S for t, by in after):
        return "ok", "the logon task began the fleet launch in time"
    if bad:
        return "unread", "%d line(s) of %s cannot be read" % (bad, RECORD_NAME)
    if not [r for r in rows if r[0] < logon - CLOCK_S]:
        return "unread", "%s holds no launch from before that logon, so a missing one proves nothing" % RECORD_NAME
    late = [t for t, by in after if by == BY_TASK]
    if late:
        return "alarm", "the logon task began the fleet launch %d s after the logon of %s (limit %d s)" % (
            late[0] - logon, clock(logon), IN_TIME_S)
    said = "; the first launch was by %s, %d s after it" % (after[0][1], after[0][0] - logon) if after else ""
    return "alarm", "the logon task did not begin a fleet launch after the logon of %s%s" % (clock(logon), said)


def arm(now=None, ask=ask_logon, boot=None, here=None):
    """The deadman arm: {"fleet_start": reason} on a late or missing start, {"fleet_start": None} on one in time, {} when it
    could not be seen or this is not Archmagi (no ticket is filed or closed on that)."""
    import deadman_check as DM
    import live_line
    if (here or live_line._here()) != live_line.HOSTS["archmagi"][0]:
        return {}
    now = now or time.time()
    path = DM.ops_dir() / "fleet_start.json"
    try:
        old = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        old = {}
    logon = None
    try:
        boot = boot or Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        logon = old["logon"] if old.get("boot") == boot and old.get("logon") else ask()
        if old.get("logon") == logon and old.get("status") in ("ok", "alarm"):
            status, why = old["status"], old["why"]      # a logon is judged once: the record keeps only the last launches
        else:
            try:
                text = (DM.ops_dir() / RECORD_NAME).read_text(encoding="utf-8")
            except FileNotFoundError:
                text = None
            status, why = judge(logon, text, now)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        status, why = "unread", "%s: %s" % (type(e).__name__, e)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = Path(str(path) + ".tmp")
        tmp.write_text(json.dumps({"t": now, "boot": boot, "logon": logon, "status": status, "why": why}, indent=1), encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        pass          # the reading is a witness; the alarm does not depend on it
    return {"ok": {"fleet_start": None}, "alarm": {"fleet_start": why}}.get(status, {})


def main():
    import deadman_check as DM
    got = arm()
    if got:
        print(got["fleet_start"] or "in time: the logon task began the fleet launch within %d s of the last logon" % IN_TIME_S)
        return 1 if got["fleet_start"] else 0
    try:
        why = json.loads((DM.ops_dir() / "fleet_start.json").read_text(encoding="utf-8"))["why"]
    except (OSError, ValueError, KeyError):
        why = "only Archmagi has fleet windows"
    print("NOT SEEN: %s" % why)
    return 3


if __name__ == "__main__":
    sys.exit(main())
