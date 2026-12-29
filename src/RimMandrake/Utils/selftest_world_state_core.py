#!/usr/bin/env python3
"""Selftest: the PRODUCTION tile-state core (JawaBenchWorldStateCore.cs) built and unit-tested offline.
One planet tile as one text line (jawa/world_state_get, jawa/world_state_put): the round trip, each line it must refuse,
and the check that every river and road link keeps two ends.
Builds bridgetools/WorldStateSelfTest through winbuild staging. The harness also calls the production bridge
handler with a two-tile fixture and checks that a refused write leaves both tiles unchanged.
Without dotnet.exe this FAILS as UNMEASURED (pass --no-cs to accept that). No game, no bridge.
Run: python3 src/RimMandrake/Utils/selftest_world_state_core.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)

MIN_UNITS = 29


def run_units():
    """Build and run the C# units -> {unit name: "" or what failed}. Raises RuntimeError when the harness did not run whole."""
    import winbuild
    proj = os.path.join(REPO, "src", "RimMandrake", "bridgetools", "WorldStateSelfTest")
    rc, rec = winbuild.stage_build(os.path.join(proj, "WorldStateSelfTest.csproj"), stage_name="WorldStateSelfTest")
    if rc:
        raise RuntimeError("the harness build FAILED (rc %s)" % rc)
    dll = winbuild.staged_win(rec, proj) + "\\bin\\Release\\net8.0\\WorldStateSelfTest.dll"
    p = winbuild.run_interop_captured([winbuild.dotnet_exe(), dll], capture_output=True, text=True, cwd="/mnt/d/Luke/dev")
    rows = [ln.strip().split(" ", 2) for ln in p.stdout.splitlines() if ln.startswith("U ")]
    count = [ln for ln in p.stdout.splitlines() if ln.startswith("U-count ")]
    want = int(count[0].split()[1]) if count else -1
    if want != len(rows) or want < MIN_UNITS or p.returncode:
        raise RuntimeError("the harness did not run whole: printed %d units, declared %s, expected >= %d, exit %s: %s"
                           % (len(rows), want, MIN_UNITS, p.returncode, p.stderr[-400:]))
    units = {}
    for _, name, says in rows:
        if name in units:
            raise RuntimeError("the harness printed unit %s twice" % name)
        units[name] = "" if says == "ok" else says
    return units


def group(units, prefix, least):
    mine = {n: w for n, w in units.items() if n.startswith(prefix)}
    bad = ["%s: %s" % x for x in mine.items() if x[1]]
    assert len(mine) >= least and not bad, "%d units %s*; failed: %s" % (len(mine), prefix, "; ".join(bad) or "none, too few ran")


def t_a_tile_line_comes_back_whole(units):
    group(units, "line.", 8)


def t_a_bad_line_is_refused_with_its_cause(units):
    group(units, "refuse.", 9)


def t_a_link_keeps_both_ends(units):
    group(units, "links.", 12)
    assert "links.bridge_refuses_one_ended_write" in units, "the bridge rejection test did not run"


def main(argv):
    if "--no-cs" in argv:
        print("world-state core: SKIPPED by --no-cs")
        return 0
    if not any(os.path.exists(c) for c in ["/mnt/c/Users/Mandrake/.dotnet/dotnet.exe", "/mnt/c/Program Files/dotnet/dotnet.exe"]):
        print("FAIL world-state core UNMEASURED: no dotnet.exe on this machine (pass --no-cs to accept)")
        return 1
    try:
        units = run_units()
    except RuntimeError as e:
        print("FAIL %s" % e)
        return 1
    bad = 0
    for t in (t_a_tile_line_comes_back_whole, t_a_bad_line_is_refused_with_its_cause, t_a_link_keeps_both_ends):
        try:
            t(units)
            print("ok   %s" % t.__name__)
        except AssertionError as e:
            bad += 1
            print("FAIL %s: %s" % (t.__name__, e))
    print("world-state core: %d units, %d promises failed" % (len(units), bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
