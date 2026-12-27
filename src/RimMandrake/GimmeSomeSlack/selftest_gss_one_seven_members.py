#!/usr/bin/env python3
"""The built DLL names no game or engine member that the game he plays lacks.

The mod compiles against RimWorld 1.6, and 1.7 is no Unity game: its UnityStubs.dll stands in for the engine, and some of its
members have another signature. A method that names such a member is never compiled: the game throws MissingMethodException
when its caller first runs, and offline nothing is red. On 2026-12-27 two of them (Bounds.Expand(Vector3), and
Mesh.SetVertices with MeshUpdateFlags) took every overhead wire off the screen on the first live run.

It reads Assemblies/RimMandrakeGimmeSomeSlack.dll with src/RimMandrake/Utils/source_index's GameVersionDiff against both games'
assemblies, and fails on each reference that resolves in 1.6 and not in 1.7. Exit 0 pass, 1 fail, 2 COULD NOT LOOK (the tool or
the game's assemblies are not on this machine).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
import rmpaths  # noqa: E402

DLL = os.path.join(HERE, "Assemblies", "RimMandrakeGimmeSomeSlack.dll")


def read(dll, build):
    tool = os.path.join(build, "gameversiondiff", "out", "GameVersionDiff.dll")
    inputs = os.path.join(build, "rimworld-source", "inputs")
    dotnet = shutil.which("dotnet") or os.path.expanduser("~/.dotnet/dotnet")
    need = [tool, dotnet, os.path.join(inputs, "1.6.4871"), os.path.join(inputs, "1.7.5028"), dll]
    gone = [p for p in need if not os.path.exists(p)]
    if gone:
        return None, "not on this machine: " + ", ".join(gone) + " (src/RimMandrake/Utils/source_index/README.md builds them)"
    with tempfile.TemporaryDirectory() as tmp:
        mods = os.path.join(tmp, "mods.txt")
        with open(mods, "w") as f:
            f.write(dll + "\n")
        p = subprocess.run([dotnet, tool, "--old", need[2], "--new", need[3], "--ref", os.path.join(inputs, "harmony-1.6"), "--mods", mods, "--out", tmp],
                           capture_output=True, text=True, env=dict(os.environ, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1"))
        if p.returncode:
            return None, "GameVersionDiff exit %d: %s" % (p.returncode, (p.stderr or p.stdout)[-400:])
        with open(os.path.join(tmp, "report.json")) as f:
            return json.load(f)["refs"], ""


def lost(refs):
    return ["%s %s: %s" % (r["type"], r.get("member") or "", r["new"]) for r in refs if r["old"] == "ok" and r["new"] != "ok"]


def main():
    refs, why = read(DLL, str(rmpaths.rm_data_root().parent / "build"))
    if refs is None:
        print("COULD NOT LOOK: " + why)
        return 2
    planted = lost(refs + [{"type": "UnityEngine.Bounds", "member": "Expand(Vector3)", "old": "ok", "new": "signature-differs"}])
    bad = lost(refs)
    if len(planted) != len(bad) + 1 or len(refs) < 500:
        print("FAIL the reading: %d references read, a planted lost member not named" % len(refs))
        return 1
    for b in bad:
        print("FAIL 1.7 has no " + b)
    print("%s: %d references into the game and the engine, %d that 1.7 lacks" % ("FAIL" if bad else "PASS", len(refs), len(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
