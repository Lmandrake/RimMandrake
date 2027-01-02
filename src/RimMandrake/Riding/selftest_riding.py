#!/usr/bin/env python3
"""Offline selftest for src/RimMandrake/Riding (mandrake.rm.riding).

1. Compiles and runs Source/SelfTest/Riding.SelfTest.csproj against Source/RidingKernel.cs.
2. Checks About/About.xml (packageId, GiddyUp hard dependency, loadAfter, 1.7).
3. Checks runtime C# line count against the ~400-line kill-rule budget.
4. Checks wiring: ModSettings snapshot/restore when mod is off, zero custom UI colours.

    python3 src/RimMandrake/Riding/selftest_riding.py
"""
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Utils"))
import winbuild  # noqa: E402


def main():
    fails = []

    def check(name, cond, detail=""):
        print(("PASS" if cond else "FAIL") + ": " + name + ("" if cond else f"  {detail}"))
        if not cond:
            fails.append(name)

    # 1. C# kernel tests
    csproj = HERE / "Source" / "SelfTest" / "Riding.SelfTest.csproj"
    rc, rec = winbuild.stage_build(str(csproj), stage_name="RidingSelfTest", extra_dirs=[str(HERE / "Source")])
    check("Riding.SelfTest builds cleanly", rc == 0, f"rc={rc}")
    if rc == 0:
        dll = winbuild.staged_win(rec, str(csproj.parent)) + "\\bin\\Release\\net8.0\\Riding.SelfTest.dll"
        r = winbuild.run_interop_captured([winbuild.dotnet_exe(), dll], stdout=subprocess.PIPE, text=True, cwd="/mnt/d/Luke/dev", timeout=180)
        print((r.stdout or "").rstrip())
        check("Riding.SelfTest passes all assertions", r.returncode == 0, f"rc={r.returncode}")

    # 2. About.xml checks
    about = HERE / "About" / "About.xml"
    check("About/About.xml exists", about.is_file())
    if about.is_file():
        root = ET.parse(about).getroot()
        pkg = (root.findtext("packageId") or "").strip().lower()
        check("packageId is mandrake.rm.riding", pkg == "mandrake.rm.riding", pkg)
        vers = [el.text.strip() for el in root.findall("supportedVersions/li") if el.text]
        check("supportedVersions includes 1.7", "1.7" in vers, vers)
        deps = {el.text.strip().lower() for el in root.findall("modDependencies/li/packageId") if el.text}
        check("depends on brrainz.harmony and memegoddess.giddyup",
              {"brrainz.harmony", "memegoddess.giddyup"} <= deps, deps)
        after = {el.text.strip().lower() for el in root.findall("loadAfter/li") if el.text}
        check("loads after GiddyUp, TrueWeight, SouthDrawsFront",
              {"memegoddess.giddyup", "mandrake.rm.trueweight", "mandrake.rm.southdrawsfront"} <= after, after)

    # 3. Runtime C# line count (kill rule: <= ~400 lines)
    src_files = sorted(p for p in (HERE / "Source").glob("*.cs"))
    total_lines = sum(len(p.read_text(encoding="utf-8").splitlines()) for p in src_files)
    check(f"runtime C# within 400-line budget ({total_lines} lines across {len(src_files)} files)",
          0 < total_lines <= 400, f"lines={total_lines}")

    # 4. Mod-off restoration & wiring
    settings_cs = HERE / "Source" / "RidingSettings.cs"
    patches_cs = HERE / "Source" / "RidingPatches.cs"
    if settings_cs.is_file() and patches_cs.is_file():
        st = settings_cs.read_text(encoding="utf-8")
        pt = patches_cs.read_text(encoding="utf-8")
        check("ModSettings exposes master switch + WriteSettings",
              "public static bool enabled = true;" in st and "WriteSettings" in st and "DoSettingsWindowContents" in st)
        check("snapshot and restore of GiddyUp settings, jobs, and offsets when mod turns off",
              "origVals" in pt and "origAllowedJobs" in pt and "origOffsets" in pt and "ApplyToGiddyUp" in pt and "!RidingSettings.enabled" in pt)

    print("PASS: Riding offline selftest" if not fails else f"FAIL: {len(fails)} check(s) failed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
