#!/usr/bin/env python3
"""selftest_trueweight.py - the laws of mass, strength, wagons and room, tried on the tables of HanSolo with the production kernel; no game.

    python3 src/RimMandrake/TrueWeight/selftest_trueweight.py

Builds Source/SelfTest with winbuild (dotnet.exe is a Windows program) and runs it once on this mod folder; each test here reads its own part
of the answer. The promises: design/specs/2027-01-01-true-weight/boundary.md. Exit 1 on a fault.
The test_live_* tests ask no game and build nothing: they give live_trueweight.py a bridge command of their own.
"""
import functools
import os
import re
import shlex
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import winbuild  # noqa: E402
sys.path.insert(0, HERE)
import live_trueweight  # noqa: E402

ST = os.path.join(HERE, "Source", "SelfTest")


@functools.lru_cache(None)
def answer():
    """The exit code and whole print of the C# test."""
    extra = [os.path.join(HERE, d) for d in ("Source/Kernel", "Defs", "tests")]
    rc, rec = winbuild.stage_build(os.path.join(ST, "TrueWeight.SelfTest.csproj"), stage_name="TrueWeightSelfTest", extra_dirs=extra)
    assert rc == 0, "the C# of the test does not build"
    mod = winbuild.staged_win(rec, os.path.join(HERE, "Defs")).rsplit("\\", 1)[0]
    dll = winbuild.staged_win(rec, ST) + "\\bin\\Release\\net8.0\\TrueWeight.SelfTest.dll"
    p = subprocess.run([winbuild.dotnet_exe(), dll, mod], cwd="/mnt/c", capture_output=True, text=True)
    print(p.stdout + p.stderr)
    return p.returncode, p.stdout


def part(name, at_least):
    rc, out = answer()
    m = re.search(rf"^PART {name} (PASS|FAIL) (\d+) of (\d+)", out, re.M)
    assert m, f"the C# test never reached its part {name!r}"
    assert m[1] == "PASS", f"{name}: {m[2]} of {m[3]}"
    assert int(m[3]) >= at_least, f"{name}: only {m[3]} checks ran"
    assert rc == 0, f"the C# test exited {rc}"


def t_a_thing_weighs_what_went_into_it():
    part("masses", 1000)


def t_a_designed_thing_costs_and_weighs_what_its_size_says():
    part("designed", 1100)


def t_a_beast_is_as_strong_as_its_body():
    part("strength", 2000)


def t_the_team_sets_what_a_wagon_moves():
    part("wagons", 20)


def t_an_orbital_hold_counts_places():
    part("room", 4)


# a bridge command: page 0 is full (the header and 399 rows), so the live test asks for a second page
BRIDGE = r"""
import sys
mode, method, args = sys.argv[1], sys.argv[-2], sys.argv[-1]
if method == "Shuttles":
    print("Shuttle orbital hold 100000 room 200\nPassengerShuttle air hold 20000 room 0\nSpaceports_ShuttleInert none hold %s room 0" % mode)
elif method != "Masses":
    print("0 errors")
elif args.split()[0] == "0":
    print("defName\tstuff\n" + "\n".join("Thing%d\t" % i for i in range(399)))
    sys.exit(1 if mode == "first-page-exit" else 0)
elif mode == "exit":
    sys.exit(1)
elif mode == "threw":
    print("Masses threw NullReferenceException")
elif mode == "no-method":
    print("No public static method Masses")
"""


def bridge(folder, mode):
    path = os.path.join(folder, "bridge.py")
    with open(path, "w", encoding="utf-8") as f:
        f.write(BRIDGE)
    return shlex.join([sys.executable, path, mode])


def test_live_a_bad_page_of_masses_is_could_not_look():
    with tempfile.TemporaryDirectory() as folder:
        for mode in ("first-page-exit", "exit", "threw", "no-method"):
            try:
                got = live_trueweight.Game(bridge(folder, mode)).masses()
            except SystemExit as e:
                assert e.code == 2, f"{mode}: exit {e.code}"
            else:
                raise AssertionError(f"{mode}: read as the end of the table, {len(got)} rows")
        got = live_trueweight.Game(bridge(folder, "end")).masses()
        assert len(got) == 399, f"an empty later page with exit 0 ends the table: {len(got)} rows"


def test_live_send_without_advance_is_refused():
    with tempfile.TemporaryDirectory() as folder:
        p = subprocess.run([sys.executable, os.path.join(HERE, "live_trueweight.py"), "--sc", bridge(folder, "end"), "--only", "send"],
                           capture_output=True, text=True)
        assert p.returncode == 2 and "--advance" in p.stderr and "PASS" not in p.stdout, f"exit {p.returncode}: {p.stdout!r}"


def test_live_a_scrap_shuttle_keeps_its_own_hold():
    """A craft of the kind "none" is scrap: the mod leaves its hold alone, and the live test reads its line."""
    with tempfile.TemporaryDirectory() as folder:
        for hold, good in (("1000", True), ("20000", False), ("100000", False)):
            live_trueweight.faults.clear()
            live_trueweight.crafts(live_trueweight.Game(bridge(folder, hold)))
            assert (not live_trueweight.faults) == good, f"a scrap shuttle with a hold of {hold}: {live_trueweight.faults}"
        live_trueweight.faults.clear()


def main():
    bad = 0
    for t in (t_a_thing_weighs_what_went_into_it, t_a_designed_thing_costs_and_weighs_what_its_size_says, t_a_beast_is_as_strong_as_its_body, t_the_team_sets_what_a_wagon_moves, t_an_orbital_hold_counts_places,
              test_live_a_bad_page_of_masses_is_could_not_look, test_live_send_without_advance_is_refused,
              test_live_a_scrap_shuttle_keeps_its_own_hold):
        try:
            t()
            print("ok  ", t.__name__)
        except AssertionError as e:
            bad = 1
            print("FAIL", t.__name__, e)
    return bad


if __name__ == "__main__":
    sys.exit(main())
