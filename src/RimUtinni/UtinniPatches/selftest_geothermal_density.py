#!/usr/bin/env python3
"""selftest_geothermal_density.py: build and run the offline checks of the campaign's geyser field.

    python3 src/RimUtinni/UtinniPatches/selftest_geothermal_density.py   exit 0 clean, 1 failed, 2 could not look (no dotnet)

Source/SelfTest/Program.cs compiles the production GeothermalDensityKernel.cs. The patch must also reach every step that
uses the game's geyser class, so its xpath is run here on a small def tree.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
DEFS = """<Defs>
  <GenStepDef><defName>SteamGeysers</defName><genStep Class="GenStep_ScatterGeysers" /></GenStepDef>
  <GenStepDef><defName>OwnGeysers</defName><genStep Class="GenStep_ScatterGeysers" /></GenStepDef>
  <GenStepDef><defName>Rocks</defName><genStep Class="GenStep_RockChunks" /></GenStepDef>
</Defs>"""


TARGET_CLASS = "RimMandrake.Utinni.UtinniPatches.GenStep_ScatterGeysersDensityField"


def patch_reaches():
    """-> the def names whose step the patch rewrites on DEFS."""
    patch = ET.parse(os.path.join(HERE, "Patches", "GeothermalDensityField.xml"))
    xpaths = [x.text for x in patch.iter("xpath")]
    assert len(xpaths) >= 2 and len(set(xpaths)) == 1, "the conditional and its match must name one xpath: %s" % xpaths
    match = patch.find(".//match")
    assert match is not None, "patch must have a <match> operation"
    assert match.findtext("attribute") == "Class", "patch must rewrite Class, got %r" % match.findtext("attribute")
    assert match.findtext("value") == TARGET_CLASS, "patch must target %s, got %r" % (TARGET_CLASS, match.findtext("value"))
    root = ET.fromstring(DEFS)
    path = xpaths[0]
    assert path.startswith("Defs/"), path
    hit = root.findall(path[len("Defs/"):])
    return [d.findtext("defName") for d in root for step in d.findall("genStep") if step in hit]


def dotnet():
    own = os.path.expanduser("~/.dotnet/dotnet")
    return own if os.path.isfile(own) else shutil.which("dotnet")


def main():
    reached = patch_reaches()
    if reached != ["SteamGeysers", "OwnGeysers"]:
        print("FAIL  the patch rewrites %s, not the two steps of the geyser class" % reached)
        return 1
    print("ok    the patch reaches the game's step and a biome's own step, and no other")
    tool = dotnet()
    if not tool:
        print("UNMEASURED, not a pass or a fail: no dotnet on this machine")
        return 2
    with tempfile.TemporaryDirectory() as stage:
        shutil.copytree(os.path.join(HERE, "Source", "SelfTest"), os.path.join(stage, "SelfTest"), ignore=shutil.ignore_patterns("bin", "obj"))
        shutil.copy(os.path.join(HERE, "Source", "GeothermalDensityKernel.cs"), stage)
        env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1", DOTNET_ROOT=os.path.dirname(os.path.realpath(tool)))
        run = subprocess.run([tool, "run", "--project", os.path.join(stage, "SelfTest"), "-c", "Release"], capture_output=True, text=True, env=env)
    print(run.stdout, end="")
    if run.returncode:
        print(run.stderr, end="")
    return 1 if run.returncode else 0


if __name__ == "__main__":
    sys.exit(main())
