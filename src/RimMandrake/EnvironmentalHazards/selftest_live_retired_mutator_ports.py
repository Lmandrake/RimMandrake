#!/usr/bin/env python3
"""selftest_live_retired_mutator_ports.py - the live check of the retired donors' ports reads the right answer.

RIMMANDRAKE_PROVE_DONOR_MUTATOR_PORTS_LOAD_IN_RUNNING_GAME. live_retired_mutator_ports.py promises: exit 0 only when
every port of the port map resolves AS ITS OWN TYPE in the running game and no Player.log line names a config error in
a port; exit 1 when a reading refutes it; exit 2 when there is no reading. A fake bridge stands in for the game.

The two harms this guards (both seen on 2026-12-09):
- three port names (RM_TarLakes, RM_MagmaticQuagmire, RM_QuicksandPits) are both a TileMutatorDef and a LandmarkDef; a
  check that keys found defs by name alone passes a missing mutator when its landmark twin loads.
- run under WSL python3 the bridge is unreachable (Windows loopback); an uncaught exception exits 1, the code that
  reads "the ports fail", where the truth is "no reading" (2).
"""
import contextlib
import io
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import live_retired_mutator_ports as L  # noqa: E402

rb = L.rb
FAILS = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


def fake_bridge(loaded, packages=L.PACKAGES, refuse=False):
    """A bridge whose game loads exactly `loaded` ({"Type/name"}) and runs `packages`."""
    class Fake:
        def __init__(self, **kw):
            pass

        def connect(self):
            if refuse:
                raise rb.RimBridgeError("cannot reach the bridge from WSL")

        def call(self, tool, params=None):
            if tool == "jawa/mod_inventory":
                return {"mods": [{"packageId": p} for p in packages]}
            if tool == "jawa/get_defs":
                rows = []
                for req in params["defs"].split(";"):
                    t, n = req.split("/", 1)
                    rows.append({"requested": req, "defType": t, "defName": n, "found": req in loaded})
                return {"defs": rows, "message": "fake"}
            raise AssertionError(tool)
    return Fake


def run(loaded, log_text="", **kw):
    with tempfile.TemporaryDirectory() as d:
        log = os.path.join(d, "Player.log")
        with open(log, "w") as f:
            f.write(log_text)
        rb.RimBridge = fake_bridge(loaded, **kw)
        rb.resolve_endpoint = lambda *a, **k: ("127.0.0.1", 1, "t")
        rb._player_log_candidates = lambda: iter([log])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = L.main()
        return rc, out.getvalue()


ALL = set(L.ports()) | {"TileMutatorDef/Caves"}
twins = sorted({w.split("/", 1)[1] for w in L.ports() if w.startswith("TileMutatorDef/")}
               & {w.split("/", 1)[1] for w in L.ports() if w.startswith("LandmarkDef/")})
check("the port map has a name shared by a mutator and a landmark (the case below is real)", bool(twins), repr(twins))

rc, out = run(ALL)
check("every port loads: exit 0", rc == 0, out)

if twins:
    rc, out = run(ALL - {"TileMutatorDef/" + twins[0]})
    check("a missing mutator whose landmark twin loads: exit 1", rc == 1, "rc=%s %s" % (rc, out))
    rc, out = run(ALL - {"LandmarkDef/" + twins[0]})
    check("a missing landmark whose mutator twin loads: exit 1", rc == 1, "rc=%s %s" % (rc, out))

single = [w for w in sorted(L.ports()) if w.split("/", 1)[1] not in twins][0]
rc, out = run(ALL - {single})
check("a missing port with no twin: exit 1", rc == 1, out)

rc, out = run(ALL, log_text="Config error in %s: bad\n" % sorted(L.ports())[0].split("/", 1)[1])
check("a config error naming a port: exit 1", rc == 1, out)

rc, out = run(ALL - {"TileMutatorDef/Caves"})
check("the vanilla control does not resolve: exit 2", rc == 2, out)

rc, out = run(ALL, packages=L.PACKAGES[:1])
check("a package absent from the running list: exit 2", rc == 2, out)

try:
    rc, out = run(ALL, refuse=True)
except BaseException as ex:  # noqa: BLE001 - an escaping exception is the fault this case reads
    rc, out = "raised %s" % type(ex).__name__, ""
check("an unreachable bridge: exit 2, never 1", rc == 2, "rc=%s %s" % (rc, out))

print("FAIL: %d case(s): %s" % (len(FAILS), ", ".join(FAILS)) if FAILS else "PASS: all cases")
sys.exit(1 if FAILS else 0)
