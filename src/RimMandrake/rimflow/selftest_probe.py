"""selftest_probe.py — the correction rule, which is the whole ruling in one function.

`contradicts()` is four lines and decides whether a seat may rewrite the one recorded
game-state variable. That is worth more tests than it has lines.

    python3 src/RimMandrake/rimflow/selftest_probe.py
"""

import os
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from rimflow import probe                                          # noqa: E402

FAILED = []


def ok(name, got, want):
    if got == want:
        print("ok    %s" % name)
    else:
        FAILED.append(name)
        print("FAIL  %s\n      got  %r\n      want %r" % (name, got, want))


def reading(running, bridge=None):
    if running is None:
        return {"running": None, "bridge": None, "implies": None,
                "evidence": "could not look"}
    if not running:
        return {"running": False, "bridge": None, "implies": "DOWN",
                "evidence": "no process"}
    return {"running": True, "bridge": bridge,
            "implies": "UP" if bridge else "LOADING", "evidence": "process alive"}


# --- the two real contradictions -------------------------------------------
ok("recorded UP but nothing running -> DOWN",
   probe.contradicts("UP", reading(False)), "DOWN")
ok("recorded LOADING but nothing running -> DOWN",
   probe.contradicts("LOADING", reading(False)), "DOWN")
ok("recorded GOING_DOWN but nothing running -> DOWN",
   probe.contradicts("GOING_DOWN", reading(False)), "DOWN")
ok("recorded DOWN but process running and bridge answers -> UP",
   probe.contradicts("DOWN", reading(True, True)), "UP")
ok("recorded DOWN but process running and bridge silent -> LOADING",
   probe.contradicts("DOWN", reading(True, False)), "LOADING")
ok("recorded DEPLOYING but process running -> UP",
   probe.contradicts("DEPLOYING", reading(True, True)), "UP")

# --- the states the machine CANNOT see, which must be left alone -----------
# DEPLOYING and DOWN are both "no process". GOING_DOWN and UP are both "process alive".
# Correcting either way would destroy something only the owner knows.
ok("DEPLOYING with nothing running is NOT a contradiction",
   probe.contradicts("DEPLOYING", reading(False)), None)
ok("DOWN with nothing running is NOT a contradiction",
   probe.contradicts("DOWN", reading(False)), None)
ok("GOING_DOWN with the process alive is NOT a contradiction",
   probe.contradicts("GOING_DOWN", reading(True, True)), None)
ok("UP with the process alive is NOT a contradiction",
   probe.contradicts("UP", reading(True, True)), None)
ok("LOADING with the process alive is NOT a contradiction",
   probe.contradicts("LOADING", reading(True, False)), None)

ok("LOADING with the bridge answering -> UP",
   probe.contradicts("LOADING", reading(True, True)), "UP")

# --- ignorance is not evidence ---------------------------------------------
# 🔴 The one that would do real damage: a host with no tasklist.exe answering "nothing
# is running" and silently rewriting a correct UP to DOWN. None must never correct.
ok("could-not-look never corrects UP",
   probe.contradicts("UP", reading(None)), None)
ok("could-not-look never corrects DOWN",
   probe.contradicts("DOWN", reading(None)), None)
ok("could-not-look never corrects LOADING",
   probe.contradicts("LOADING", reading(None)), None)

# --- the process list names the game by either exe ----------------------------
# 🔴 RimWorld 1.7 runs as RimWorld.exe (ArchBig 1.7.5028 since 2026-12-03); a probe that looked only for RimWorldWin64
# read a running game DOWN (measured 2026-12-10 10:08 PST: `./game` said NOT RUNNING beside a loading ArchBig, pid 32840).
class _Out:
    def __init__(self, stdout, returncode=0):
        self.stdout, self.returncode = stdout, returncode


def _alive_with(listing):
    real = probe.subprocess.run
    probe.subprocess.run = lambda *a, **k: _Out(listing)
    try:
        return probe._process_alive()
    finally:
        probe.subprocess.run = real


ok("1.7's RimWorld.exe in the process list -> running",
   _alive_with("RimWorld.exe                 32840 Console    1  1,589,740 K\n"), True)
ok("1.6's RimWorldWin64.exe in the process list -> running",
   _alive_with("RimWorldWin64.exe            32840 Console    1  1,589,740 K\n"), True)
ok("neither exe in the process list -> not running",
   _alive_with("explorer.exe                 1234 Console    1     90,000 K\n"), False)

# A failed Windows listener query leaves the bridge state unknown.
with TemporaryDirectory() as temp:
    with patch.dict(os.environ, {"RIMFLOW_PROBE": ""}), \
         patch.object(probe, "CACHE", os.path.join(temp, "probe.json")), \
         patch.object(probe, "_bridge_port", return_value=5174), \
         patch.object(probe, "_under_wsl", return_value=True), \
         patch.object(probe.subprocess, "run", side_effect=[
             _Out("RimWorld.exe 32840 Console 1 1,589,740 K\n"), _Out("", 1)
         ]):
        failed_listener = probe.measure(use_cache=False)
ok("failed netstat leaves bridge unknown", failed_listener["bridge"], None)
ok("failed netstat reports an unknown bridge reading",
   "BRIDGE NOT PROBED" in failed_listener["evidence"], True)


print()
if FAILED:
    print("%d FAILED: %s" % (len(FAILED), ", ".join(FAILED)))
    sys.exit(1)
print("all passed")
