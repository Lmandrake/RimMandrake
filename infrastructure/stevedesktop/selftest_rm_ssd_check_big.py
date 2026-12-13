#!/usr/bin/env python3
"""selftest_rm_ssd_check_big.py - rm_ssd_check.py reads ~/rmbig (the second NVMe disk) as well as ~/rm.

The danger (SteveDesktop, 2026-12-12 11:20 PM PST on): ~/rmbig became its own 300 GB disk (C:\\WSL\\rmssd\\rmbig.vhdx). A check
that read only ~/rm would keep writing ON_NVME and keep the live promise on reading.json fresh while ~/rmbig had fallen back
to a folder on the hard disk (the unmounted mount point is a plain folder: every helper clone and scratch tree would land
on the slow disk with no alarm), or was mounted from another disk.

Offline: mount_info() and windows_bus() are patched; nothing is mounted and no Windows program starts.
Exit 0 all pass, 1 on any failure.
"""
import importlib.util
import json
import os
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("rm_ssd_check", os.path.join(HERE, "rm_ssd", "rm_ssd_check.py"))
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)

FAILS = []


def check(ok, msg):
    print("%s  %s" % ("PASS" if ok else "FAIL", msg))
    if not ok:
        FAILS.append(msg)


def disks(rm="ok", big="ok"):
    """-> a stand-in for mount_info(mp): the state of the mount point mp."""
    def info(mp):
        which, uuid = (rm, C.UUID) if mp == C.MP else (big, C.BIG_UUID)
        if which == "absent":
            return {"mounted": False}
        return {"mounted": True, "source": "/dev/sdX", "uuid": uuid if which == "ok" else "0000-other", "free_gb": 12.3}
    return info


def run(rm="ok", big="ok", bus=("NVMe", "")):
    with patch.object(C, "mount_info", disks(rm, big)), patch.object(C, "windows_bus", lambda: bus):
        return C.measure()


def main():
    r = run()
    check(r["verdict"] == "ON_NVME" and r.get("big_free_gb") == 12.3 and r.get("big_mount") == C.BIG_MP,
          "both disks mounted from their own file systems, C: on NVMe -> ON_NVME, and the record carries ~/rmbig's free room (%s)" % r)
    r = run(big="absent")
    check(r["verdict"] == "BIG_NOT_MOUNTED" and C.BIG_MP in r["why"],
          "~/rmbig is a plain folder on the hard disk (disk not mounted) -> BIG_NOT_MOUNTED, never ON_NVME (%s)" % r["verdict"])
    r = run(big="other")
    check(r["verdict"] == "BIG_WRONG_DISK" and C.BIG_MP in r["why"],
          "~/rmbig is mounted from another file system -> BIG_WRONG_DISK (%s)" % r["verdict"])
    r = run(rm="absent", big="absent")
    check(r["verdict"] == "NOT_MOUNTED", "~/rm gone first: its verdict is still NOT_MOUNTED, as before (%s)" % r["verdict"])
    r = run(rm="other")
    check(r["verdict"] == "WRONG_DISK", "~/rm on another disk: WRONG_DISK, as before (%s)" % r["verdict"])
    r = run(bus=(None, "powershell.exe rc=1: x"))
    check(r["verdict"] == "COULD_NOT_LOOK", "bus unreadable -> COULD_NOT_LOOK (%s)" % r["verdict"])
    r = run(bus=("SATA", ""))
    check(r["verdict"] == "NOT_NVME", "C: on SATA -> NOT_NVME (%s)" % r["verdict"])
    seen = {}

    def fake_run(argv, **kw):
        seen["cmd"] = argv[-1]
        seen["interop"] = (kw.get("env") or {}).get("WSL_INTEROP")
        return SimpleNamespace(returncode=0, stdout="NVMe\r\n", stderr="")
    socket = "/run/WSL/597_interop"
    with patch.object(C, "interop_env", return_value={"WSL_INTEROP": socket}), \
         patch.object(C.subprocess, "run", fake_run):
        bus, why = C.windows_bus()
    check(bus == "NVMe" and C.VHD in seen["cmd"] and C.BIG_VHD in seen["cmd"],
          "the Windows read looks for both disk files, rm.vhdx and rmbig.vhdx, before it reads the bus (%s)" % seen.get("cmd"))
    check(seen["interop"] == socket,
          "the Windows read receives the resolved socket so the systemd timer can launch PowerShell (%s)" % seen["interop"])
    with tempfile.TemporaryDirectory() as d, patch.object(C, "STATE", d):
        for kw, want in (({}, True), ({"big": "absent"}, False)):
            if os.path.exists(os.path.join(d, "reading.json")):
                os.remove(os.path.join(d, "reading.json"))
            with patch.object(C, "mount_info", disks(**kw)), patch.object(C, "windows_bus", lambda: ("NVMe", "")):
                rc = C.main()
            has = os.path.exists(os.path.join(d, "reading.json"))
            last = json.load(open(os.path.join(d, "last.json")))["verdict"]
            check(has is want and (rc == 0) is want,
                  "%s: reading.json %s (the live promise goes stale as soon as ~/rmbig leaves its disk), exit %d, last.json %s"
                  % (kw or "both ok", "written" if has else "not written", rc, last))
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
