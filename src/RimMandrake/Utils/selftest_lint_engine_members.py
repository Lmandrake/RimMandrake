#!/usr/bin/env python3
"""Every member of Unity that a committed DLL of ours calls is in the engine of RimWorld 1.7 (lint_engine_members.py).

    python3 src/RimMandrake/Utils/selftest_lint_engine_members.py
Exit 0 passed, 1 failed; "SKIP" and 0 where the engine's DLL is not on this machine.
"""
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lint_engine_members as L  # noqa: E402

DLL = os.path.join(L.SRC, "CreatureBehaviors", "Assemblies", "RimMandrake.CreatureBehaviors.dll")


PROJECT = """<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>net8.0</TargetFramework>
<AssemblyName>%s</AssemblyName><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup>
<ItemGroup>%s</ItemGroup></Project>"""
# Outer.Inner and Other.Inner share a bare name: the engine below holds Gone on Other.Inner only.
LIB = """namespace UnityEngine { public static class Outer { public static class Inner { public static void Kept() { } %s } }
public static class Other { public static class Inner { public static void Gone() { } } } }"""
USE = """public static class Uses { public static void All() { UnityEngine.Outer.Inner.Kept(); UnityEngine.Outer.Inner.Gone(); UnityEngine.Other.Inner.Gone(); } }"""


def nested_faults():
    """A member of a nested type, on a DLL that this test compiles: -> the faults; None where there is no dotnet."""
    dotnet = shutil.which("dotnet") or os.path.expanduser("~/.dotnet/dotnet")
    if not os.path.isfile(dotnet):
        return None
    env = dict(os.environ, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1", DOTNET_ROLL_FORWARD="Major")
    with tempfile.TemporaryDirectory() as tmp:
        def build(folder, name, code, reference=""):
            os.makedirs(os.path.join(tmp, folder))
            with open(os.path.join(tmp, folder, "C.cs"), "w") as f:
                f.write(code)
            with open(os.path.join(tmp, folder, name + ".csproj"), "w") as f:
                f.write(PROJECT % (name, '<Compile Include="C.cs" />' + reference))
            out = os.path.join(tmp, folder, "out")
            b = subprocess.run([dotnet, "build", os.path.join(tmp, folder, name + ".csproj"), "-o", out, "--nologo", "-v", "quiet",
                                "-nodeReuse:false", "--disable-build-servers"], capture_output=True, text=True, env=env)
            if b.returncode:
                raise AssertionError("the planted DLL does not compile\n" + b.stdout + b.stderr)
            return os.path.join(out, name + ".dll")

        full = build("full", "UnityEngine.Planted", LIB % "public static void Gone() { }")
        engine = build("engine", "UnityEngine.Planted", LIB % "")
        use = build("use", "Consumer", USE, '<Reference Include="UnityEngine.Planted"><HintPath>%s</HintPath></Reference>' % full)
        faults = []
        if L.missing(use, *L.engine_members(full)):
            faults.append("a nested member that the engine holds was reported missing")
        got = L.missing(use, *L.engine_members(engine))
        if [(t, m) for t, m, _ in got] != [("UnityEngine.Outer/Inner", "Gone")]:
            faults.append("a member missing from a nested type was not reported as that type's: %s" % got)
        return faults


def main():
    try:
        import dnfile  # noqa: F401
    except ImportError as e:
        print("SKIP: %s" % e)
        return 0
    faults = nested_faults()
    if faults is None:
        print("SKIP the nested type: no dotnet on this machine")
        faults = []
    try:
        members, bases = L.engine_members(L.ENGINE)
    except (ImportError, OSError) as e:
        print("\n".join("FAIL " + f for f in faults) or "SKIP: %s" % e)
        return 1 if faults else 0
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
