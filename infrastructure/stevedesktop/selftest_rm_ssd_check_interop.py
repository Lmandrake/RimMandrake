#!/usr/bin/env python3
"""selftest_rm_ssd_check_interop.py - rm_ssd_check.py starts powershell.exe through a live WSL interop socket.

The danger (SteveDesktop, 2026-12-12 11:45 PM to 2026-12-13 4:00 AM PST): after a WSL restart the timer's unit (systemd
--user, no WSL_INTEROP in its environment) got 'powershell.exe: Invalid argument' at every run, 21 in a row, the verdict
read COULD_NOT_LOOK and the live promise on reading.json broke, while the same command from an ssh shell answered.

Offline: a fake /run/WSL folder and an injected probe; no Windows program starts. Exit 0 all pass, 1 on any failure.
"""
import importlib.util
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


def main():
    with tempfile.TemporaryDirectory() as d:
        for n in ("1_interop", "2_interop", "597_interop", "1952_interop", "notes.txt"):
            open(os.path.join(d, n), "w").close()
        live = {os.path.join(d, "1952_interop")}
        asked = []

        def probe(sock):
            asked.append(os.path.basename(sock))
            return sock in live

        env = C.interop_env({"PATH": "/usr/bin"}, wsl_dir=d, probe=probe)
        check(env.get("WSL_INTEROP") == os.path.join(d, "1952_interop") and asked[:2] == ["597_interop", "1952_interop"],
              "a-unit-with-no-interop-socket-finds-a-live-one: no WSL_INTEROP in the environment -> the first socket "
              "that answers, session sockets (pid > 2) before the boot ones (%s, asked %s)" % (env.get("WSL_INTEROP"), asked))
        asked.clear()
        mine = os.path.join(d, "597_interop")
        live.add(mine)
        env = C.interop_env({"WSL_INTEROP": mine}, wsl_dir=d, probe=probe)
        check(env["WSL_INTEROP"] == mine and asked == ["597_interop"],
              "...a live inherited socket is kept and asked first (%s)" % asked)
        env = C.interop_env({"PATH": "/usr/bin"}, wsl_dir=d, probe=lambda s: False)
        check("WSL_INTEROP" not in env, "...no socket answers: the environment is unchanged, so the failure names itself")
        env = C.interop_env({"PATH": "/usr/bin"}, wsl_dir=os.path.join(d, "absent"), probe=probe)
        check("WSL_INTEROP" not in env, "...no /run/WSL folder (not WSL): the environment is unchanged")
        seen = {}

        def fake_run(argv, **kw):
            seen["env"] = kw.get("env")
            return SimpleNamespace(returncode=0, stdout="NVMe\r\n", stderr="")
        with patch.object(C, "interop_env", lambda: {"WSL_INTEROP": "/run/WSL/live_interop"}), \
                patch.object(C.subprocess, "run", fake_run):
            bus, why = C.windows_bus()
        check(bus == "NVMe" and (seen.get("env") or {}).get("WSL_INTEROP") == "/run/WSL/live_interop",
              "...and powershell.exe starts with that socket in its environment (%s / %s)" % (bus, seen.get("env")))
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
