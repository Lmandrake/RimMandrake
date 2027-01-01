#!/usr/bin/env python3
"""selftest_ship_research.py - the ship's own research in the Antiquities mod is the fast curve that the user ruled.

His ruling of 2027-01-01: "The fast variant" (S doubled, cap 1.5), so S after the five stages is 0.1, 0.3, 0.7, 1.3, 1.5 of two
Jawa's 280 points a day. The danger: a changed number in the stage defs, in the shipped settings or in the arithmetic moves the
day of every later stage of the campaign, and nothing in the game looks wrong.
The test reads the numbers that the mod ships and runs the mod's own arithmetic (Source/SelfTest) on them.
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
MOD = os.path.join(REPO, "src", "RimUtinni", "Antiquities")
RULED = [0.1, 0.3, 0.7, 1.3, 1.5]
TWO_JAWA = 280.0
DOTNET = ("/mnt/c/Users/Mandrake/.dotnet/dotnet.exe", "/mnt/c/Users/sjlewis/.dotnet/dotnet.exe",
          "/mnt/c/Program Files/dotnet/dotnet.exe")


def read(*p):
    with open(os.path.join(MOD, *p), encoding="utf-8-sig") as f:
        return f.read()


def base_shares():
    root = ET.fromstring(read("Defs", "ResearchProjectDefs", "RUT_Antiquities_Research.xml").encode("utf-8"))
    return [d.findtext(".//shipShare", "0") for d in root.findall("ResearchProjectDef")]


def shipped(name, settings):
    return re.search(r"public static float %s = ([\d.]+)f;" % name, settings).group(1)


def curve(args):
    """The mod's own arithmetic on these numbers. Only the Windows .NET SDK builds here, from a stage on D: (winbuild.py)."""
    dotnet = next((c for c in DOTNET if os.path.isfile(c)), None)
    if dotnet is None:
        raise SystemExit("COULD NOT LOOK: no dotnet.exe at %r" % (DOTNET,))
    import winbuild
    proj = os.path.join(MOD, "Source", "SelfTest", "ShipResearch.SelfTest.csproj")
    rc, rec = winbuild.stage_build(proj, stage_name="SelfTest_ship_research")
    if rc:
        raise SystemExit("COULD NOT LOOK: the self-test did not build (%s)" % rc)
    p = winbuild.run_interop_captured([dotnet, "run", "--project", winbuild.staged_win(rec, proj), "-c", "Release",
                                       "--no-build", "--"] + args, capture_output=True, text=True)
    if p.returncode:
        raise SystemExit("COULD NOT LOOK: dotnet ended %d\n%s%s" % (p.returncode, p.stdout[-1500:], p.stderr[-1500:]))
    return [float(x) for x in p.stdout.split()[-5:]]


def main():
    settings, source = read("Source", "AntiquitiesMod.cs"), read("Source", "ShipResearch.cs")
    nums = [shipped(n, settings) for n in ("shipResearchSpeed", "shipResearchCap", "shipResearchPointsPerDay")]
    pulse = re.search(r"PulseTicks = (\d+);", source).group(1)
    got = curve(nums + [pulse] + base_shares())
    want = [s * TWO_JAWA for s in RULED]
    bad = [(g, w) for g, w in zip(got, want) if abs(g - w) > 0.01 * w]
    for name in ("shipResearchEnabled", "shipResearchSpeed", "shipResearchCap", "shipResearchPointsPerDay"):
        if 'Scribe_Values.Look(ref %s, "%s"' % (name, name) not in settings:
            bad.append("the setting %s is not saved" % name)
    print("points a day after each stage:", got, "ruled:", want)
    print("FAIL " + repr(bad) if bad or len(got) != 5 else "PASS")
    return 1 if bad or len(got) != 5 else 0


if __name__ == "__main__":
    sys.exit(main())
