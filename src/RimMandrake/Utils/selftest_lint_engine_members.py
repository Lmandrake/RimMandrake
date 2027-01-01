#!/usr/bin/env python3
"""Every member of Unity that a committed DLL of ours calls is in the engine of RimWorld 1.7 (lint_engine_members.py).

    python3 src/RimMandrake/Utils/selftest_lint_engine_members.py
Exit 0 passed, 1 failed; "SKIP" and 0 where the engine's DLL is not on this machine.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lint_engine_members as L  # noqa: E402

DLL = os.path.join(L.SRC, "CreatureBehaviors", "Assemblies", "RimMandrake.CreatureBehaviors.dll")


def main():
    try:
        members, bases = L.engine_members(L.ENGINE)
    except (ImportError, OSError) as e:
        print("SKIP: %s" % e)
        return 0
    faults = []
    if ("get_volume", 0) not in members["UnityEngine.AudioSource"] or ("get_rolloffMode", 0) in members["UnityEngine.AudioSource"]:
        faults.append("the engine was read wrong: AudioSource has a readable volume and no readable rolloffMode")
    # planted fault: an engine with one member less must be seen
    members["UnityEngine.AudioSource"].discard(("set_volume", 1))
    members["UnityEngine.AudioSource"].discard(("set_rolloffMode", 1))
    if not any(m in ("set_volume", "set_rolloffMode") for _, m, _ in L.missing(DLL, members, bases)):
        faults.append("a member taken out of the engine was not reported")
    if L.main([]) != 0:
        faults.append("a committed DLL calls a member that the game does not hold (see the lines above)")
    print("\n".join("FAIL " + f for f in faults) or "PASSED")
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
