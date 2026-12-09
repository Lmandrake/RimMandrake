#!/usr/bin/env python3
"""Offline selftest for RIMMANDRAKE_FIX_BACTA_FLUID_TURNS_WITH_TANK. No game, no bridge.

Verifies:
  1. RSW_BactaTank.xml declares rotatable=true, size=(1,2), and CompProperties_BactaImmersion fluidBarSize/Offset.
  2. CompBactaImmersion.cs no longer passes `rotation = Rot4.North` to GenDraw.DrawFillableBar, delegates to
     BactaFluidBarLayout.Compute with parent.Rotation, and RimMandrake.StarWars.Bacta.csproj compiles both files.
  3. The shipped RimMandrake.StarWars.Bacta.dll.srchash matches CompBactaImmersion.cs, BactaFluidBarLayout.cs, and
     the built DLL (no stale DLL left behind after a C# edit).
  4. The production C# kernel BactaFluidBarLayout.cs, built into a plain net8.0 exe via winbuild.stage_build and run
     with the XML's own fluidBarSize/fluidBarOffset/size, passes all 4 rotations x 25/50/100% fills and offset-rotation
     checks against a verbatim Verse.GenDraw.DrawFillableBar model.

    python3 src/RimStarWars/Bacta/selftest_bacta_fluid_bar.py
"""
import hashlib
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
sys.path.insert(0, UTILS)
import winbuild  # noqa: E402

TANK_XML = os.path.join(HERE, "Defs", "ThingDefs_Buildings", "RSW_BactaTank.xml")
COMP_CS = os.path.join(HERE, "Source", "CompBactaImmersion.cs")
LAYOUT_CS = os.path.join(HERE, "Source", "BactaFluidBarLayout.cs")
MOD_CSPROJ = os.path.join(HERE, "Source", "RimMandrake.StarWars.Bacta.csproj")
DLL_PATH = os.path.join(HERE, "Assemblies", "RimMandrake.StarWars.Bacta.dll")
SRCHASH_PATH = DLL_PATH + ".srchash"
SELFTEST_DIR = os.path.join(HERE, "Source", "SelfTest")
SELFTEST_CSPROJ = os.path.join(SELFTEST_DIR, "RimMandrake.StarWars.Bacta.SelfTest.csproj")

FAILS = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


def parse_vec2(text):
    parts = [p.strip() for p in text.strip().strip("()").split(",")]
    return float(parts[0]), float(parts[1])


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_srchash(path):
    dll_hash = None
    files = {}
    with open(path, encoding="utf-8") as f:
        for raw in f:
            line = raw.strip()
            if not line:
                continue
            if line.startswith("# dll:"):
                dll_hash = line.split(":", 1)[1].strip()
            elif not line.startswith("#"):
                parts = line.split(None, 1)
                if len(parts) == 2:
                    files[parts[1].strip()] = parts[0].strip()
    return dll_hash, files


def main():
    # 1. Read real XML dimensions from RSW_BactaTank.xml
    root = ET.parse(TANK_XML).getroot()
    tank = next(
        (d for d in root.findall("ThingDef") if (d.findtext("defName") or "").strip() == "RSW_BactaTank"),
        None,
    )
    check("RSW_BactaTank ThingDef present", tank is not None)
    if tank is None:
        return 1

    rotatable = (tank.findtext("rotatable") or "").strip().lower() == "true"
    size_w, size_h = parse_vec2(tank.findtext("size") or "(0,0)")
    check("RSW_BactaTank is rotatable (1,2)", rotatable and size_w == 1.0 and size_h == 2.0,
          "rotatable=%s size=(%s,%s)" % (rotatable, size_w, size_h))

    imm_comp = next(
        (li for li in tank.findall("./comps/li")
         if (li.get("Class") or "").endswith("CompProperties_BactaImmersion")),
        None,
    )
    check("CompProperties_BactaImmersion present in RSW_BactaTank.xml", imm_comp is not None)
    if imm_comp is None:
        return 1
    bar_w, bar_h = parse_vec2(imm_comp.findtext("fluidBarSize") or "(0.55,1.45)")
    off_x, off_y = parse_vec2(imm_comp.findtext("fluidBarOffset") or "(0,0)")

    # 2. Wiring checks on CompBactaImmersion.cs and csproj
    comp_src = open(COMP_CS, encoding="utf-8").read()
    check("CompBactaImmersion.cs lacks `rotation = Rot4.North`",
          "rotation = Rot4.North" not in comp_src,
          "still passes hardcoded Rot4.North to DrawFillableBar")
    check("CompBactaImmersion.cs calls BactaFluidBarLayout.Compute",
          "BactaFluidBarLayout.Compute(" in comp_src,
          "PostDraw does not delegate layout math to BactaFluidBarLayout.Compute")
    check("CompBactaImmersion.cs passes parent.Rotation into fluid bar layout",
          bool(re.search(r"BactaFluidBarLayout\.Compute\([^;]*parent\.Rotation", comp_src, re.S)),
          "parent.Rotation not passed to BactaFluidBarLayout.Compute")
    check("BactaFluidBarLayout.cs exists", os.path.isfile(LAYOUT_CS))

    csproj_src = open(MOD_CSPROJ, encoding="utf-8").read()
    check("mod csproj compiles BactaFluidBarLayout.cs",
          'Include="BactaFluidBarLayout.cs"' in csproj_src)

    # 3. DLL & .srchash freshness check
    dll_hash, src_hashes = parse_srchash(SRCHASH_PATH)
    check("DLL sha256 matches .srchash", dll_hash == sha256_file(DLL_PATH),
          "srchash=%s actual=%s" % (dll_hash, sha256_file(DLL_PATH)))
    check("CompBactaImmersion.cs sha256 matches .srchash",
          src_hashes.get("CompBactaImmersion.cs") == sha256_file(COMP_CS),
          "srchash=%s actual=%s" % (src_hashes.get("CompBactaImmersion.cs"), sha256_file(COMP_CS)))
    if os.path.isfile(LAYOUT_CS):
        check("BactaFluidBarLayout.cs sha256 matches .srchash",
              src_hashes.get("BactaFluidBarLayout.cs") == sha256_file(LAYOUT_CS),
              "srchash=%s actual=%s" % (src_hashes.get("BactaFluidBarLayout.cs"), sha256_file(LAYOUT_CS)))
    else:
        check("BactaFluidBarLayout.cs sha256 matches .srchash", False, "BactaFluidBarLayout.cs missing")

    # 4. Build and run the production C# layout kernel selftest
    if os.path.isfile(LAYOUT_CS):
        rc, rec = winbuild.stage_build(SELFTEST_CSPROJ, stage_name="BactaFluidBarSelfTest")
        check("C# layout selftest builds", rc == 0, "stage_build rc=%s" % rc)
        if rc == 0:
            dll = winbuild.staged_win(rec, SELFTEST_DIR) + "\\bin\\Release\\net8.0\\RimMandrake.StarWars.Bacta.SelfTest.dll"
            args = [winbuild.dotnet_exe(), dll,
                    str(bar_w), str(bar_h), str(off_x), str(off_y), str(size_w), str(size_h)]
            k = winbuild.run_interop(args, cwd="/mnt/d/Luke/dev", timeout=None)
            check("C# layout selftest passes all rotations/fills/offsets", k == 0, "exit=%s" % k)
    else:
        check("C# layout selftest builds", False, "BactaFluidBarLayout.cs missing")

    print("selftest_bacta_fluid_bar: %s" % ("FAIL %s" % FAILS if FAILS else "ok"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
