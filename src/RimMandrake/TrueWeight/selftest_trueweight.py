#!/usr/bin/env python3
"""selftest_trueweight.py - the laws of mass, strength, wagons and room, tried on the tables of HanSolo with the production kernel; no game.

    python3 src/RimMandrake/TrueWeight/selftest_trueweight.py

Builds Source/SelfTest with winbuild (dotnet.exe is a Windows program) and runs it once on this mod folder; each test here reads its own part
of the answer. The promises: design/specs/2027-01-01-true-weight/boundary.md. Exit 1 on a fault.
"""
import functools
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
import winbuild  # noqa: E402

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


def t_a_beast_is_as_strong_as_its_body():
    part("strength", 2000)


def t_the_team_sets_what_a_wagon_moves():
    part("wagons", 20)


def t_an_orbital_hold_counts_places():
    part("room", 4)


def main():
    bad = 0
    for t in (t_a_thing_weighs_what_went_into_it, t_a_beast_is_as_strong_as_its_body, t_the_team_sets_what_a_wagon_moves, t_an_orbital_hold_counts_places):
        try:
            t()
            print("ok  ", t.__name__)
        except AssertionError as e:
            bad = 1
            print("FAIL", t.__name__, e)
    return bad


if __name__ == "__main__":
    sys.exit(main())
