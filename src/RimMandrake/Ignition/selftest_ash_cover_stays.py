#!/usr/bin/env python3
"""selftest_ash_cover_stays.py -- T_ASH_COVER_STAYS: fallen ash draws as grey cover that stays until swept or washed.

Bar ash: "A player sees ash drift onto exposed paths, sees a mound where supplies are buried and can recover those
supplies by clearing the ash."

The danger (the user's look at the Ignition 0.2.0 walk, ArchBig, 2026-12-12 about 8:50 AM PST): "the ash on the ground
is so sparse it reads strange that so much ash gathered around objects but not on the map. The ash FALL still adds ash
that is then rapidly also removed ... WAY more ash needs to stack up on the map and cover things". The ash depth itself
stays (RM_AshKernel lowers it only for rain or a sweep; the dn_ash_storm run of 2026-12-11 read 0.51-0.66 on the path
after the storm), but Ignition drew it only as vanilla Filth_Ash: at most five small clumps per cell however deep, a
scatter that a pawn can clean away for good while the depth stays. Nothing drew the depth as cover.

Each check names what it guards:
  kernel     the C# ash cases pass, among them: ash/cover_whole_at_burial_depth (the cover is faint at a dusting, whole
             at burial depth, never drawn under the visible depth), ash/cover_stays_after_fall_ends (2000 air steps after
             a fall ends with no rain and no sweep, every cell keeps its cover; rain takes it down; a sweep clears it),
             ash/cover_redrawn_only_on_change (RM_AshShow asks the world to redraw a cell's cover only when its cover
             level changes, and a pawn cleaning the ash clumps leaves the cover as it is),
             ash/cover_under_filth_and_hides_clumps (the live look on Steve2, 2026-12-12: dark stripes along section
             borders where a neighbouring section's clumps drew under the cover; the cover's render queue lies below
             every transparent layer, and clumps hide wherever the cover draws (they read as soot speckle over
             the grey), with one Things redraw at the change).
  mesh       the game layer finalizes visible cover in the ash render queue and uncovers the center of a swept cell.
  print      the shipped prefix suppresses spawned clumps under any cover and draws the clumps soot keeps on bare
             ground.
  layer      the game draws the cover: a SectionLayer in Source/Game reads the map's ash depth through
             RM_AshKernel.CoverOpacity and redraws on Ignition's own map-mesh flag RM_AshCover, which a MapMeshFlagDef
             in Defs declares; AshShowWorld.CoverChanged marks that flag; the layer's file is compiled; the layer's
             material takes RM_AshCoverLook.RenderQueue; a Harmony prefix on Thing.Print skips Filth_Ash where
             AshClumpsHiddenAt says the cover hides the clumps.
  game print (--game-print) RimWorld 1.7's Things section calls the actual Harmony-patched print path headlessly.
             Supply the directory containing Assembly-CSharp.dll and UnityStubs.dll and the path to 1.7's 0Harmony.dll.
             This check requires the .NET 10 SDK. The default offline checks require no game installation.
Exit 0 green, 1 red.

    python3 src/RimMandrake/Ignition/selftest_ash_cover_stays.py
"""
from __future__ import annotations

import argparse
import glob
import os
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from selftest_ignition import (  # noqa: E402
    _run_csharp_harness, _stage_root, _wsl_to_win, check_game_smoke, find_dotnet, run_step,
)

CASES = ("ash/cover_whole_at_burial_depth", "ash/cover_stays_after_fall_ends", "ash/cover_redrawn_only_on_change",
         "ash/cover_under_filth_and_hides_clumps")
FLAG = "RM_AshCover"
FAILS: list[str] = []


def check(ok: bool, what: str) -> None:
    print("%s  %s" % ("PASS" if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


def strip_comments(src: str) -> str:
    return re.sub(r"//[^\n]*|/\*.*?\*/", "", src, flags=re.S)


def check_kernel() -> None:
    tests = open(os.path.join(HERE, "Source", "SelfTest", "AshShowTests.cs"), encoding="utf-8").read()
    for case in CASES:
        check('"%s"' % case in tests, "kernel: the C# case %s exists" % case)
    dotnet = find_dotnet()
    if dotnet is None:
        check(False, "kernel: the dotnet SDK is required to run the C# ash cases")
        return
    ok, out = _run_csharp_harness(dotnet, "ash")
    check(ok, "kernel: the C# ash suite passes (%s)" % (out.strip().splitlines()[-1] if out.strip() else "no output"))
    check(check_game_smoke(dotnet, "ash_filth"),
          "mesh and print: the finalized cover uses the ash queue, a sweep uncovers the cell center, "
          "and the print prefix hides clumps under the cover")


def check_layer() -> None:
    game = os.path.join(HERE, "Source", "Game")
    srcs = {os.path.basename(p): strip_comments(open(p, encoding="utf-8").read())
            for p in glob.glob(os.path.join(game, "*.cs"))}
    layers = [n for n, s in srcs.items()
              if re.search(r"class \w+\s*:\s*SectionLayer\b", s) and "ashDepth" in s and "CoverOpacity(" in s]
    check(bool(layers), "layer: a SectionLayer in Source/Game draws the ash depth through RM_AshKernel.CoverOpacity")
    for name in layers:
        s = srcs[name]
        check("relevantChangeTypes" in s and FLAG in s,
              "layer: %s redraws on the %s map-mesh flag" % (name, FLAG))
        proj = open(os.path.join(HERE, "Source", "RimMandrake_Ignition.csproj"), encoding="utf-8").read()
        check(("Game\\%s" % name) in proj, "layer: %s is compiled (RimMandrake_Ignition.csproj)" % name)
    declared = False
    for xml in glob.glob(os.path.join(HERE, "Defs", "**", "*.xml"), recursive=True):
        try:
            root = ET.parse(xml).getroot()
        except ET.ParseError:
            continue
        for d in root.findall("MapMeshFlagDef"):
            declared = declared or d.findtext("defName") == FLAG
    check(declared, "layer: a MapMeshFlagDef %s is declared in Defs" % FLAG)
    sky = srcs.get("HeatAshSky.cs", "")
    m = re.search(r"void CoverChanged\(int i[^)]*\)\s*\{(.*?)\n            \}|void CoverChanged\(int i[^)]*\)\s*=>([^;]*);", sky, flags=re.S)
    body = (m.group(1) or m.group(2) or "") if m else ""
    check(bool(m) and ("cover" in body.lower() or FLAG in body),
          "layer: AshShowWorld.CoverChanged queues or marks the cover's redraw")
    check(FLAG in sky or any(FLAG in s for n, s in srcs.items() if n != "HeatAshSky.cs"),
          "layer: the game code marks %s dirty" % FLAG)
    for name in layers:
        check(re.search(r"renderQueue\s*=\s*RM_AshCoverLook\.RenderQueue", srcs[name]) is not None,
              "layer: %s draws in RM_AshCoverLook.RenderQueue, below the clumps (no section-border stripes)" % name)
    prefix = False
    for s in srcs.values():
        for m in re.finditer(r"\[HarmonyPatch\(typeof\(Thing\),\s*nameof\(Thing\.Print\)\)\](.*?)\n    \}", s, flags=re.S):
            prefix = prefix or ("Prefix" in m.group(1) and "Filth_Ash" in m.group(1) and "AshClumpsHiddenAt" in m.group(1))
    check(prefix, "layer: a Thing.Print prefix hides Filth_Ash where AshClumpsHiddenAt says the cover hides the clumps")


def check_game_print(game_root: Path, harmony: Path) -> None:
    dotnet = find_dotnet()
    if dotnet is None:
        check(False, "game print: the .NET 10 SDK is required")
        return
    assemblies = [game_root / (name + ".dll")
                  for name in ("Assembly-CSharp", "UnityStubs", "Brutal.Core.Logging")] + [harmony]
    missing = [str(path) for path in assemblies if not path.is_file()]
    if missing:
        check(False, "game print: missing " + ", ".join(missing))
        return

    stage = _stage_root() if dotnet.lower().endswith(".exe") else None
    if stage is not None:
        stage.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="ignition-ash-print-", dir=stage) as tmp:
        folder = Path(tmp)
        source = Path(HERE) / "Source"
        shutil.copyfile(source / "SelfTest" / "AshPrintGameCheck.cs.txt", folder / "Program.cs")
        patches = (source / "Game" / "Patches.cs").read_text(encoding="utf-8")
        declaration = patches.index("public static class Patch_Thing_Print_AshCoverHidesClumps")
        line = patches.rindex("\n", 0, declaration)
        start = patches.rindex("\n", 0, line)
        end = patches.index("\n    }", declaration) + len("\n    }")
        (folder / "AshClumpPrint.cs").write_text(
            "using HarmonyLib; using RimWorld; using Verse; namespace RimMandrake.Ignition {\n"
            + patches[start:end] + "\n}", encoding="utf-8",
        )
        project = folder / "AshPrintGameCheck.csproj"
        root = ET.Element("Project", Sdk="Microsoft.NET.Sdk")
        properties = ET.SubElement(root, "PropertyGroup")
        ET.SubElement(properties, "OutputType").text = "Exe"
        ET.SubElement(properties, "TargetFramework").text = "net10.0"
        references = ET.SubElement(root, "ItemGroup")
        for assembly in assemblies:
            hint = _wsl_to_win(assembly) if stage is not None else str(assembly.resolve())
            ET.SubElement(ET.SubElement(references, "Reference", Include=assembly.stem), "HintPath").text = hint
        ET.ElementTree(root).write(project, encoding="utf-8")
        project_arg = _wsl_to_win(project) if stage is not None else str(project)
        ok, _ = run_step("ash_game_print", [dotnet, "run", "--project", project_arg, "-c", "Release"])
        check(ok, "game print: the Things section hides covered clumps and prints bare clumps")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--game-print", nargs=2, metavar=("GAME_ROOT", "HARMONY_DLL"),
                        help="also check the print path with the installed RimWorld 1.7 and Harmony assemblies")
    args = parser.parse_args()
    check_kernel()
    check_layer()
    if args.game_print:
        check_game_print(*(Path(path) for path in args.game_print))
    print("%s: %d failing" % ("RED" if FAILS else "GREEN", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
