#!/usr/bin/env python3
"""WSL-side watchdog for the Windows telemetry stack (rm-telemetry-health.timer, every 2 min).

The Windows scheduled task "RimMandrake\\Telemetry" runs supervise.py every minute and is the real
keeper; this is the second pair of eyes, the same shape as rm-pulse-health: if telemetryd's
heartbeat (E:\\telemetry\\state\\heartbeat.json) is older than 3 minutes, kick the task once
(`schtasks /Run`) and say so in the journal. It never starts Windows processes itself.

A fresh heartbeat with VictoriaMetrics down for longer than VM_DOWN_S exits 1: the failed unit is what ops_watch reads
(timers.failed_units), and no other program carries a telemetry alarm out.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcommon import cfg, read_json, write_json_atomic  # noqa: E402

STALE_S = 180
# Danger: VictoriaMetrics crashes on every start and nobody hears (2026-12-27 7:21 PM PST, a crash each minute, this
# check "ok"). supervise.py starts it again each minute, so ten minutes is ten starts that did not hold.
VM_DOWN_S = 600
# A systemd user unit runs with a bare PATH, so the bare name raised FileNotFoundError and the unit went failed
# without kicking (5 failures 2026-11-23..26). Windows interop keeps the exe at a fixed path.
SCHTASKS_FALLBACK = "/mnt/c/Windows/System32/schtasks.exe"


def schtasks() -> str:
    return shutil.which("schtasks.exe") or SCHTASKS_FALLBACK


def vm_down_s(state: str, hb: dict) -> float:
    """Age of a reported VM outage, including when the Windows spool cannot be written."""
    state_home = os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state")
    # Keep this on the WSL side so a full Windows volume cannot hide the outage.
    marker = os.path.join(state_home, "rimmandrake", "telemetry-vm-error-since.json")
    if not hb.get("vm_error"):
        try:
            os.unlink(marker)
        except FileNotFoundError:
            pass
        return 0.0

    now = time.time()
    since = read_json(marker)
    if not isinstance(since, (int, float)) or not 0 < since <= now:
        since = now
        write_json_atomic(marker, since)
    try:  # store._spool names a batch spool_<time_ns>_<pid>_<seq>.jsonl
        held = [int(f.split("_")[1]) for f in os.listdir(os.path.join(state, "vm_spool")) if f.startswith("spool_")]
    except (OSError, ValueError, IndexError):
        held = []
    return now - min(since, min(held) / 1e9) if held else now - since


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    st = cfg()["state"]
    if not os.path.isdir(st):
        print("telemetry state dir absent: not installed (UNMEASURED)")
        return 0
    if os.path.exists(os.path.join(st, "DISABLED")):
        print("telemetry DISABLED (state/DISABLED present): not kicking")
        return 0
    hb = read_json(os.path.join(st, "heartbeat.json"))
    at = hb.get("at") if isinstance(hb, dict) else None
    agev = time.time() - at if isinstance(at, (int, float)) and not isinstance(at, bool) else None
    if agev is not None and agev < STALE_S:
        down = vm_down_s(st, hb)
        if down > VM_DOWN_S:
            print(f"VictoriaMetrics DOWN for {down / 60:.0f} min, telemetryd reports: {hb.get('vm_error')}; "
                  f"read {os.path.join(os.path.dirname(st), 'logs', 'victoriametrics.log')}")
            return 1
        print(f"telemetryd heartbeat {agev:.0f}s old: ok (vm_error={hb.get('vm_error')})")
        return 0
    print(f"telemetryd heartbeat {'missing' if agev is None else f'{agev:.0f}s old'}: kicking RimMandrake\\Telemetry")
    if "--kick" in argv:
        r = subprocess.run([schtasks(), "/Run", "/TN", "RimMandrake\\Telemetry"], capture_output=True, text=True, timeout=60)
        print("kicked" if r.returncode == 0 else f"kick FAILED: {r.stderr.strip()}")
        return 0 if r.returncode == 0 else 1
    return 1


if __name__ == "__main__":
    sys.exit(main())
